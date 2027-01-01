from wada import roles


def test_accent():
    assert roles.accent_of(["#b6bfc1", "#cc1236", "#a1a39a"]) == "#cc1236"
    assert roles.accent_of(["#006eb8", "#cc1236"]) is None


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name)
