# 가벼운 파이썬 이미지 사용
FROM python:3.10-slim

# 작업 디렉토리 설정
WORKDIR /app

# 의존성 파일 복사 및 설치
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 소스 코드 복사
COPY server.py .

# (.env 파일은 복사하지 않습니다. 환경변수는 배포 플랫폼에서 설정합니다.)

# 포트 설정 (Railway 등은 PORT 환경변수를 주입함)
ENV PORT=8000

# 서버 실행 명령어
CMD uvicorn server:app --host 0.0.0.0 --port $PORT