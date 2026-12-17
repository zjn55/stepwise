# 拾级 Stepwise —— 一条命令跑起来
# Windows 用 PowerShell 执行；Make 未安装时直接抄下面的命令即可。

BACKEND := backend
FRONTEND := frontend
PY := $(BACKEND)/.venv/Scripts/python.exe

.PHONY: help setup dev backend dev-frontend test lint e2e clean

help:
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
	cd $(FRONTEND) && npm run test -- --run

lint:
	cd $(BACKEND) && .venv/Scripts/python.exe -m ruff check app tests
	cd $(FRONTEND) && npm run typecheck

e2e:
	cd $(FRONTEND) && npx playwright test

clean:
	rm -rf $(BACKEND)/stepwise.db $(BACKEND)/test_stepwise.db $(FRONTEND)/dist
