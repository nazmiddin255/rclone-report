from rclone_report.confparse import (
    is_encrypted_text,
    parse_config_text,
    read_config,
    sanitize_spec,
)

from conftest import DRIVE_OWN_ID, DRIVE_SHARED_KEY


def test_drive_own_client_id():
    [r] = parse_config_text(DRIVE_OWN_ID)
    assert (r.name, r.type, r.has_client_id, r.has_token) == ("gdrive", "drive", True, True)
    assert r.uses_oauth and r.authorised is True
    assert r.type_name == "Google Drive"


def test_drive_shared_key():
    [r] = parse_config_text(DRIVE_SHARED_KEY)
    assert r.has_client_id is False and r.has_token is True


def test_empty_client_id_counts_as_missing():
    [r] = parse_config_text("[g]\ntype = drive\nclient_id =\ntoken = {}\n")
    assert r.has_client_id is False


def test_token_missing():
    [r] = parse_config_text("[box1]\ntype = box\n")
    assert r.authorised is False


def test_service_account_needs_no_token():
    [r] = parse_config_text("[g]\ntype = drive\nservice_account_file = /x.json\n")
    assert r.uses_oauth is False and r.authorised is None


def test_non_oauth_remote():
    [r] = parse_config_text("[s3]\ntype = s3\naccess_key_id = AKIA\nsecret_access_key = SECRET123\n")
    assert r.authorised is None and r.type_name == "S3"


def test_crypt_alias_union_wraps():
    text = (
        "[secret]\ntype = crypt\nremote = gdrive:encrypted\npassword = SECRET123\npassword2 = X\n"
        "[docs]\ntype = alias\nremote = gdrive:Linux_Kompyuter/Documents\n"
        "[all]\ntype = union\nupstreams = gdrive: dropbox:backup:ro\n"
        "[otf]\ntype = alias\nremote = :s3,secret_access_key=SECRET123:bucket\n"
    )
    by = {r.name: r for r in parse_config_text(text)}
    assert by["secret"].wraps == ("gdrive:encrypted",)
    assert by["docs"].wraps == ("gdrive:Linux_Kompyuter/Documents",)
    assert by["all"].wraps == ("gdrive:", "dropbox:backup:ro")
    assert "SECRET123" not in repr(by["otf"]) and by["otf"].wraps == (":s3…",)


def test_no_secret_survives_parsing():
    text = DRIVE_OWN_ID + "[c]\ntype = crypt\nremote = gdrive:x\npassword = SECRET123\nkey = KEY123\n"
    dump = repr(parse_config_text(text))
    for s in ("SECRET123", "TOKEN123", "REFRESH123", "KEY123", "1234-abc"):
        assert s not in dump


def test_comments_and_odd_lines():
    text = "# comment\n; other\n\njunk line\n[a]\n  type =  Drive  \n[b]\ntype=onedrive\ntoken=x\n"
    rs = parse_config_text(text)
    assert [(r.name, r.type) for r in rs] == [("a", "drive"), ("b", "onedrive")]


def test_encrypted_detection(tmp_path):
    text = "# Encrypted rclone configuration File\n\nRCLONE_ENCRYPT_V0:\nabcdefSECRET\n"
    assert is_encrypted_text(text)
    p = tmp_path / "rclone.conf"
    p.write_text(text)
    info = read_config(p)
    assert info.state == "encrypted" and info.remotes == []


def test_missing_and_empty(tmp_path):
    assert read_config(tmp_path / "nope.conf").state == "missing"
    assert read_config(None).state == "missing"
    p = tmp_path / "rclone.conf"
    p.write_text("")
    assert read_config(p).state == "empty"
    p.write_text("# only comments\n")
    assert read_config(p).state == "empty"


def test_sanitize_spec():
    assert sanitize_spec("gdrive:Linux_Kompyuter/Videos") == "gdrive:Linux_Kompyuter/Videos"
    assert sanitize_spec("gdrive,client_secret=X:path") == "gdrive…"
    assert sanitize_spec(":drive,token=X:") == ":drive…"
