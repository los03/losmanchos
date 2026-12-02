from agent.parser import classify, Kind


def test_done():
    assert classify("DONE").kind == Kind.DONE
    assert classify("**DONE**").kind == Kind.DONE
    assert classify("done!").kind == Kind.DONE


def test_bash_block():
    p = classify("```bash\nls -la\n```")
    assert p.kind == Kind.COMMAND
    assert p.content == "ls -la"


def test_python_block():
    p = classify("```python\nprint(1)\n```")
    assert p.kind == Kind.COMMAND
    assert "python3 _tmp.py" in p.content


def test_bare_command():
    assert classify("ls -la").kind == Kind.COMMAND
    assert classify("ENV=1 ls").kind == Kind.COMMAND


def test_chat():
    assert classify("Merhaba, nasılsın?").kind == Kind.CHAT


def test_memory():
    p = classify("MEMORY: kullanıcı APK modding yapıyor")
    assert p.kind == Kind.MEMORY
