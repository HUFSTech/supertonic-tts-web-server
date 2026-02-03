FROM python:3.13-bookworm

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir gunicorn

COPY . .
RUN chmod +x /app/entrypoint.sh
EXPOSE 80

ENV WORKERS=2
ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["gunicorn"]
