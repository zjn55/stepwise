"""附件上传、文本解析与学习上下文拼装（v1.3）。

后端只负责「接收文件 → 解析成纯文本 → 保存 → 生成时拼入统一上下文」；
不针对简历、实验指导书等文件类型做额外业务分支，具体想学什么由用户输入和 AI 判断。
"""

from __future__ import annotations

import io
import json
import mimetypes
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from fastapi import UploadFile
from pypdf import PdfReader
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..ai.models import AttachmentText
from ..ai.prompts import unified_context
from ..errors import ApiError, not_found
from ..models import Project, UploadedFile
from ..schemas import FileOut
from .utils import new_id

MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_TEXT_CHARS = 50_000
MAX_USER_TOTAL_BYTES = 100 * 1024 * 1024  # 每用户累计上传总大小 100 MB
MAX_USER_TOTAL_TEXT_CHARS = 500_000  # 每用户累计解析文本 500,000 字符
ALLOWED_EXTENSIONS = {".txt", ".docx", ".pdf"}


class FileParseError(Exception):
    """附件无法解析成可读文本。"""


def _parse_txt(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise FileParseError("文本文件编码无法识别，请另存为 UTF-8 后重试")


def _parse_docx(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            xml_bytes = archive.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
    except Exception as exc:  # noqa: BLE001 - 损坏/非 docx 统一按解析失败处理
        raise FileParseError("DOCX 文件无法读取，请确认文件没有损坏") from exc

    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paragraphs: list[str] = []
    for para in root.findall(".//w:p", ns):
        chunks: list[str] = []
        for node in para.iter():
            tag = node.tag.rsplit("}", 1)[-1]
            if tag == "t":
                chunks.append(node.text or "")
            elif tag == "tab":
                chunks.append("\t")
            elif tag == "br":
                chunks.append("\n")
        line = "".join(chunks).strip()
        if line:
            paragraphs.append(line)
    return "\n".join(paragraphs)


def _parse_pdf(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:  # noqa: BLE001
                raise FileParseError("PDF 已加密，无法提取文字") from exc
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
    except FileParseError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise FileParseError("PDF 文件无法读取，请确认文件没有损坏") from exc
    return "\n\n".join(page for page in pages if page)


def extract_text(filename: str, data: bytes) -> str:
    """按扩展名提取纯文本；不支持的类型或空内容抛 FileParseError。

    Args:
        filename: 上传时的原始文件名，用于取扩展名；str。
        data: 文件二进制内容；bytes。
    Returns:
        归一化后的文本（最多 MAX_TEXT_CHARS 字符）。
    """
    suffix = Path(filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise FileParseError("仅支持 .txt / .docx / .pdf 文件")
    if suffix == ".txt":
        text = _parse_txt(data)
    elif suffix == ".docx":
        text = _parse_docx(data)
    else:
        text = _parse_pdf(data)
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        raise FileParseError("文件里没有可提取的文字内容（扫描版 PDF 暂不支持）")
    return text[:MAX_TEXT_CHARS]


async def store_upload(db: Session, user_id: str, upload: UploadFile) -> UploadedFile:
    """读取上传文件、解析文本并写入 uploaded_files 表。"""
    name = (upload.filename or "").strip() or "未命名文件"
    suffix = Path(name).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ApiError(
            "VALIDATION_FAILED",
            422,
            "仅支持 .txt / .docx / .pdf 文件",
            {"reason": "FILE_TYPE_NOT_ALLOWED"},
        )
    data = await upload.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise ApiError(
            "VALIDATION_FAILED",
            422,
            "单个文件不能超过 10 MB",
            {"reason": "FILE_TOO_LARGE"},
        )
    if not data:
        raise ApiError(
            "FILE_PARSE_FAILED",
            422,
            "文件内容为空，无法解析",
            {"reason": "FILE_UNREADABLE"},
        )
    used_bytes = (
        db.query(func.coalesce(func.sum(UploadedFile.size), 0))
        .filter(UploadedFile.user_id == user_id)
        .scalar()
        or 0
    )
    if used_bytes + len(data) > MAX_USER_TOTAL_BYTES:
        raise ApiError(
            "VALIDATION_FAILED",
            422,
            "上传空间已满：累计上传文件总大小不能超过 100 MB",
            {
                "reason": "FILE_QUOTA_EXCEEDED",
                "quotaBytes": MAX_USER_TOTAL_BYTES,
                "usedBytes": int(used_bytes),
                "fileBytes": len(data),
            },
        )
    try:
        text = extract_text(name, data)
    except FileParseError as exc:
        raise ApiError(
            "FILE_PARSE_FAILED", 422, str(exc), {"reason": "FILE_UNREADABLE"}
        ) from None
    used_text = (
        db.query(func.coalesce(func.sum(UploadedFile.text_length), 0))
        .filter(UploadedFile.user_id == user_id)
        .scalar()
        or 0
    )
    if used_text + len(text) > MAX_USER_TOTAL_TEXT_CHARS:
        raise ApiError(
            "VALIDATION_FAILED",
            422,
            "上传空间已满：累计解析文本不能超过 500,000 字符",
            {
                "reason": "FILE_TEXT_QUOTA_EXCEEDED",
                "quotaChars": MAX_USER_TOTAL_TEXT_CHARS,
                "usedChars": int(used_text),
                "fileChars": len(text),
            },
        )

    row = UploadedFile(
        id=new_id("file"),
        user_id=user_id,
        name=name,
        mime_type=upload.content_type
        or mimetypes.guess_type(name)[0]
        or "application/octet-stream",
        size=len(data),
        status="parsed",
        text_length=len(text),
        text_content=text,
    )
    db.add(row)
    db.commit()
    return row


def file_out(row: UploadedFile) -> FileOut:
    return FileOut(
        file_id=row.id,
        name=row.name,
        mime_type=row.mime_type,
        size=row.size,
        status=row.status,  # type: ignore[arg-type]
        text_length=row.text_length,
        created_at=row.created_at,
    )


def parse_file_ids(project: Project) -> list[str]:
    try:
        value = json.loads(project.file_ids or "[]")
        return [str(x) for x in value] if isinstance(value, list) else []
    except (TypeError, json.JSONDecodeError):
        return []


def get_user_files(
    db: Session, user_id: str, file_ids: list[str]
) -> list[UploadedFile]:
    """按请求顺序取出属于当前用户的附件；缺失或越权一律 404。"""
    unique_ids = list(dict.fromkeys(fid for fid in file_ids if fid))
    if not unique_ids:
        return []
    rows = (
        db.query(UploadedFile)
        .filter(UploadedFile.user_id == user_id, UploadedFile.id.in_(unique_ids))
        .all()
    )
    by_id = {row.id: row for row in rows}
    ordered = [by_id[fid] for fid in unique_ids if fid in by_id]
    if len(ordered) != len(unique_ids):
        raise not_found("附件")
    return ordered


def attachments_from_files(files: list[UploadedFile]) -> list[AttachmentText]:
    return [AttachmentText(name=f.name, text=f.text_content or "") for f in files]


def build_learning_context(db: Session, project: Project) -> str:
    """把项目保存的用户原文和附件文本拼成统一学习上下文，供单元规划 / 课堂生成使用。"""
    file_ids = parse_file_ids(project)
    if file_ids:
        rows = db.query(UploadedFile).filter(UploadedFile.id.in_(file_ids)).all()
        by_id = {row.id: row for row in rows}
        attachments = [
            AttachmentText(name=by_id[fid].name, text=by_id[fid].text_content or "")
            for fid in file_ids
            if fid in by_id
        ]
    else:
        attachments = []
    return unified_context(project.job_description, attachments)
