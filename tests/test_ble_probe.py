from tools.ble_probe import classify_advertisement, parse_hex_payload, redact_address


def test_redact_address_keeps_only_prefix_for_local_correlation():
    assert redact_address("00:11:22:33:44:55") == "00:11:22:xx:xx:xx"


def test_redact_address_handles_non_mac():
    assert redact_address("not-a-mac") == "<redacted-non-mac>"


def test_parse_hex_payload_accepts_spaces_and_colons():
    assert parse_hex_payload("AB 00 03:ff-71_80") == bytes.fromhex("ab0003ff7180")


def test_parse_hex_payload_rejects_odd_length():
    try:
        parse_hex_payload("abc")
    except ValueError as exc:
        assert "even" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_classify_advertisement_detects_xfkj_service_and_manufacturer():
    signatures = classify_advertisement(
        ["6e401301-b5a3-f393-e0a9-e50e24dcca9d"], {0x050B: b"\x01\x02"}
    )
    assert "xfkj-fitpro-main" in signatures
    assert "fitpro-manufacturer-id-0x050b" in signatures


def test_classify_advertisement_detects_reference_dt78_service():
    assert classify_advertisement(
        ["6e400001-b5a3-f393-e0a9-e50e24dcca9e"], {}
    ) == ["dt78-nus-e-reference"]
