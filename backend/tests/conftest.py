import os
import tempfile

TMP = tempfile.mkdtemp(prefix="baodeshang-test-")
os.environ["DATA_DIR"] = TMP
os.environ["DB_PATH"] = os.path.join(TMP, "test.db")
os.environ["UPLOAD_DIR"] = os.path.join(TMP, "uploads")
os.environ["DEEPSEEK_API_KEY"] = ""
