FROM python:3.11.11-slim-bookworm
USER root
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-17-jre-headless curl && rm -rf /var/lib/apt/lists/*
ENV JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 SPARK_LOCAL_IP=127.0.0.1
WORKDIR /app
COPY industrial/requirements-lock.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
RUN mkdir -p /opt/spark-jars && curl -fsSL https://repo.maven.apache.org/maven2/org/apache/hadoop/hadoop-aws/3.3.4/hadoop-aws-3.3.4.jar -o /opt/spark-jars/hadoop-aws-3.3.4.jar && curl -fsSL https://repo.maven.apache.org/maven2/com/amazonaws/aws-java-sdk-bundle/1.12.262/aws-java-sdk-bundle-1.12.262.jar -o /opt/spark-jars/aws-java-sdk-bundle-1.12.262.jar
RUN echo '53f9ae03c681a30a50aa17524bd9790ab596b28481858e54efd989a826ed3a4a  /opt/spark-jars/hadoop-aws-3.3.4.jar' | sha256sum -c - && echo '873fe7cf495126619997bec21c44de5d992544aea7e632fdc77adb1a0915bae5  /opt/spark-jars/aws-java-sdk-bundle-1.12.262.jar' | sha256sum -c -
COPY industrial /app/industrial
COPY pipelines /app/pipelines
COPY configs /app/configs
COPY tests /app/tests
CMD ["uvicorn", "industrial.servico:app", "--host", "0.0.0.0", "--port", "8000"]
