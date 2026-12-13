#!/bin/sh
set -eu
cp /config/kafka.properties /tmp/server.properties
admin=$(cat /segredos/kafka-admin)
app=$(cat /segredos/kafka-app)
printf 'listener.name.sasl_plaintext.plain.sasl.jaas.config=org.apache.kafka.common.security.plain.PlainLoginModule required username="admin" password="%s" user_admin="%s" user_acmetech="%s";\n' "$admin" "$admin" "$app" >> /tmp/server.properties
/opt/kafka/bin/kafka-storage.sh format --ignore-formatted -t MkU3OEVBNTcwNTJENDM2Qk -c /tmp/server.properties
exec /opt/kafka/bin/kafka-server-start.sh /tmp/server.properties
