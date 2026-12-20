import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/earthscape_db")
    MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "earthscape_db")

    HDFS_NAMENODE = os.getenv("HDFS_NAMENODE", "hdfs://localhost:9000")
    HDFS_RAW_PATH = os.getenv("HDFS_RAW_PATH", "/earthscape/raw")
    HDFS_PROCESSED_PATH = os.getenv("HDFS_PROCESSED_PATH", "/earthscape/processed")
    HADOOP_STREAMING_JAR = os.getenv("HADOOP_STREAMING_JAR", "")

    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.example.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", 587))
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "")

    ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "")
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    RAW_DATA_DIR = os.path.join(BASE_DIR, "data", "raw")
    PROCESSED_DATA_DIR = os.path.join(BASE_DIR, "data", "processed")
    MODEL_DIR = os.path.join(BASE_DIR, "ml", "saved_models")
    LOG_DIR = os.path.join(BASE_DIR, "logs")
