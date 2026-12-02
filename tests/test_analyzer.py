from agent.analyzer import Analysis, format_analysis


def test_analysis_valid():
    a = Analysis(goal="HTTPS trafiği izle", domain="network")
    assert a.is_valid()


def test_analysis_empty():
    a = Analysis()
    assert not a.is_valid()


def test_analysis_format():
    a = Analysis(goal="test", domain="test", strategy="deneme")
    s = format_analysis(a)
    assert "test" in s


def test_analysis_format_empty():
    a = Analysis()
    assert format_analysis(a) == ""
