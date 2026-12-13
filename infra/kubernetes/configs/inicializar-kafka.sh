#!/bin/sh
set -eu
admin=$(cat /segredos/kafka-admin)
printf 'security.protocol=SASL_PLAINTEXT\nsasl.mechanism=PLAIN\nsasl.jaas.config=org.apache.kafka.common.security.plain.PlainLoginModule required username="admin" password="%s";\n' "$admin" > /tmp/admin.properties
/opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --command-config /tmp/admin.properties --create --if-not-exists --topic acmetech.comercial.inferencia.lotes.v1 --partitions 3 --replication-factor 1
/opt/kafka/bin/kafka-acls.sh --bootstrap-server kafka:9092 --command-config /tmp/admin.properties --add --allow-principal User:acmetech --operation Read --operation Write --operation Describe --topic acmetech.comercial.inferencia.lotes.v1
/opt/kafka/bin/kafka-acls.sh --bootstrap-server kafka:9092 --command-config /tmp/admin.properties --add --allow-principal User:acmetech --operation Read --group acmetech-comercial-inferencia-v1
/opt/kafka/bin/kafka-acls.sh --bootstrap-server kafka:9092 --command-config /tmp/admin.properties --add --allow-principal User:acmetech --operation IdempotentWrite --cluster
