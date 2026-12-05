import os

from pyspark.sql import SparkSession


def sessao():
    return (
        SparkSession.builder.appName("AcmeTech-ID-Entrega2")
        .master(os.getenv("SPARK_MASTER", "local[2]"))
        .config("spark.driver.memory", "1g")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "false")
        .config(
            "spark.jars",
            "/opt/spark-jars/hadoop-aws-3.3.4.jar,/opt/spark-jars/aws-java-sdk-bundle-1.12.262.jar",
        )
        .config(
            "spark.hadoop.fs.s3a.endpoint",
            os.getenv("ENDPOINT_S3", "http://seaweedfs:8333"),
        )
        .config(
            "spark.hadoop.fs.s3a.access.key", os.getenv("AWS_ACCESS_KEY_ID", "acmetech")
        )
        .config(
            "spark.hadoop.fs.s3a.secret.key",
            os.getenv("AWS_SECRET_ACCESS_KEY", "acmetech123"),
        )
        .config("spark.hadoop.fs.s3a.path.style.access", "true")
        .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
        .config(
            "spark.hadoop.fs.s3a.aws.credentials.provider",
            "org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider",
        )
        .config("spark.hadoop.fs.s3a.connection.maximum", "8")
        .getOrCreate()
    )
