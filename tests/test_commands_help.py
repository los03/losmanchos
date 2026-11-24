def test_komutlar(): 
    from agent.commands_help import commands_text as c
    t = c(); assert "/evrimles" in t and "/edin" in t and "/durum" in t and "KOMUTLAR" in t
