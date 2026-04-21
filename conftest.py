import pytest
import session

@pytest.fixture(autouse=True)
def isolate_session_file(tmp_path):
    """每个测试用独立的 session 文件，防止污染真实 session.json"""
    original = session.SESSION_FILE
    session.SESSION_FILE = str(tmp_path / "test_session.json")
    yield
    session.SESSION_FILE = original