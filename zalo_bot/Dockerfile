FROM python:3.12-alpine
RUN apk add --no-cache tzdata ca-certificates
WORKDIR /opt/zalo
COPY bot.py reports.py ./
CMD ["python", "-u", "-B", "bot.py"]
