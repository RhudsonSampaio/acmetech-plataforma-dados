FROM acmetech-industrial:entrega-2
COPY industrial/id3/jars.json /tmp/jars-id3.json
COPY industrial/id3/preparar_jars.py /tmp/preparar-jars-id3.py
RUN python /tmp/preparar-jars-id3.py && pip install --no-cache-dir confluent-kafka==2.8.0
COPY industrial /app/industrial
COPY configs /app/configs
CMD ["uvicorn", "industrial.id3.servico:app", "--host", "0.0.0.0", "--port", "8000"]
