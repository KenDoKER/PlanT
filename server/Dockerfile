FROM python:3.12-slim AS application
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home plant
COPY . .
USER plant
CMD ["uvicorn","app:application","--host","0.0.0.0","--port","8000","--lifespan","off","--no-access-log"]

FROM application AS tests
USER root
RUN pip install --no-cache-dir -r requirements-test.txt
USER plant
CMD ["python","-m","pytest","-q","-p","no:cacheprovider"]

FROM application AS runtime
