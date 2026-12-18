# 拾级 Stepwise —— 一条命令跑起来
# Windows 用 PowerShell 执行；Make 未安装时直接抄下面的命令即可。

BACKEND := backend
FRONTEND := frontend
PY := $(BACKEND)/.venv/Scripts/python.exe

.PHONY: help setup dev backend dev-frontend test lint e2e clean up down seed

help:
	@echo "make up         Docker Compose 启动前后端与持久卷"
	@echo "make down       停止容器，保留数据"
	@echo "make seed       在运行中的 api 容器写入演示课程"
	@echo "make setup      建虚拟环境 + 装前后端依赖"
	@echo "make dev        同时起后端(8000)与前端(5173)"
	@echo "make test       后端 pytest + 前端 vitest"
	@echo "make e2e        Playwright 端到端（需先 make dev）"
	@echo "make lint       后端 ruff + 前端 tsc 类型检查"

setup:
	cd $(BACKEND) && python -m venv .venv
	$(PY) -m pip install -U pip
	$(PY) -m pip install -r $(BACKEND)/requirements.txt
	cd $(FRONTEND) && npm install

backend:
	cd $(BACKEND) && .venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8000

dev-frontend:
	cd $(FRONTEND) && npm run dev

dev:
	start "stepwise-api" cmd /c "cd /d $(CURDIR)/$(BACKEND) && .venv\\Scripts\\python.exe -m uvicorn app.main:app --reload --port 8000"
	cd $(FRONTEND) && npm run dev

test:
	cd $(BACKEND) && .venv/Scripts/python.exe -m pytest -q
	cd $(FRONTEND) && npm test -- --run --exclude "e2e/**" --passWithNoTests

lint:
	cd $(BACKEND) && .venv/Scripts/python.exe -m ruff check .
	cd $(BACKEND) && .venv/Scripts/python.exe -m ruff format --check .
	cd $(FRONTEND) && npm run typecheck

e2e:
	cd $(FRONTEND) && npx playwright test

clean:
	rm -rf $(BACKEND)/stepwise.db $(BACKEND)/test_stepwise.db $(FRONTEND)/dist

up:
	docker compose up -d --build --wait

down:
	docker compose down

seed:
	docker compose exec -T api python scripts/seed_demo.py
