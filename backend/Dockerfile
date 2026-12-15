FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir -r requirements.txt -c requirements.lock && useradd -m studio && mkdir .data && chown studio .data
COPY app app
USER studio
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
