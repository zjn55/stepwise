"""v1.3 附件上传接口：只接收并解析文本，不调用 AI。"""

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import FileOut
from ..services.files import file_out, store_upload
from .deps import require_user

router = APIRouter(prefix="/api/files", tags=["files"])


@router.post(
    "",
    response_model=FileOut,
    status_code=201,
    summary="上传学习资料（txt / docx / pdf）并解析为文本",
)
async def upload_file(
    file: UploadFile = File(...),
    user_id: str = Depends(require_user),
    db: Session = Depends(get_db),
):
    row = await store_upload(db, user_id, file)
    return file_out(row)
