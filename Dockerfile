FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8000 \
    DATABASE_URL=sqlite:////data/stepwise.db
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --system --user-group stepwise \
    && mkdir /data && chown stepwise:stepwise /data
COPY backend/app ./app
COPY backend/scripts/seed_demo.py ./scripts/seed_demo.py
USER stepwise
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"$PORT\" --workers 1"]
