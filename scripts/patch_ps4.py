"""Narrow fixes for unauthenticated PS4 USB requests in GP2040-CE v0.7.12."""


def patch_ps4(source, replace_once):
    path = source / "src/drivers/ps4/PS4Driver.cpp"
    text = path.read_text()
    start = text.index("uint16_t PS4Driver::get_report(")
    end = text.index("// Only PS4 does anything with set report", start)
    get = text[start:end]
    get = replace_once(get,
        "        memcpy(buffer, &ps4Report, sizeof(ps4Report));\n        return sizeof(ps4Report);",
        "        const uint16_t length = MIN(reqlen, sizeof(ps4Report));\n"
        "        memcpy(buffer, &ps4Report, length);\n        return length;")
    get = replace_once(get,
        "    // Do nothing if we do not have host authentication data or a driver to run on\n"
        "    if ( ps4AuthData == nullptr || ps4AuthDriver == nullptr) {\n"
        "        return sizeof(ps4Report);\n    }",
        "    // Public controller information is valid without an authentication provider.\n"
        "    // Unsupported auth requests must stall, not return uninitialized data.\n"
        "    const bool publicReport = report_id == PS4AuthReport::PS4_GET_CALIBRATION ||\n"
        "        report_id == PS4AuthReport::PS4_DEFINITION ||\n"
        "        report_id == PS4AuthReport::PS4_GET_MAC_ADDRESS ||\n"
        "        report_id == PS4AuthReport::PS4_GET_VERSION_DATE ||\n"
        "        report_id == PS4AuthReport::PS4_RESET_AUTH;\n"
        "    if (!publicReport && (ps4AuthData == nullptr || ps4AuthDriver == nullptr))\n"
        "        return 0;")
    # A host may request either a truncated report or a buffer larger than the
    # report. Never read past a response object or report a fabricated length.
    for obj in ("output_0x02", "controllerConfig", "output_0x12", "output_0xa3", "output_0xf3"):
        old = f"            if (reqlen < sizeof({obj})) {{\n                return -1;\n            }}\n"
        get = get.replace(old, "")
        get = get.replace(f"MAX(reqlen, sizeof({obj}))", f"MIN(reqlen, sizeof({obj}))")
    get = replace_once(get,
        "        case PS4AuthReport::PS4_GET_SIGNATURE_NONCE:\n",
        "        case PS4AuthReport::PS4_GET_SIGNATURE_NONCE:\n"
        "            if (reqlen < 63) return 0;\n")
    get = replace_once(get,
        "        case PS4AuthReport::PS4_GET_SIGNING_STATE:  // Are we ready to sign?\n",
        "        case PS4AuthReport::PS4_GET_SIGNING_STATE:  // Are we ready to sign?\n"
        "            if (reqlen < 15) return 0;\n")
    get = replace_once(get,
        "            ps4AuthData->passthrough_state = GPAuthState::auth_idle_state;\n"
        "            ps4AuthDriver->resetAuth(); // reset our auth driver (ps4 keys or usb host)",
        "            if (ps4AuthData != nullptr && ps4AuthDriver != nullptr) {\n"
        "                ps4AuthData->passthrough_state = GPAuthState::auth_idle_state;\n"
        "                ps4AuthDriver->resetAuth();\n            }")
    get = get.replace("    return -1;\n}", "    return 0;\n}")
    text = text[:start] + get + text[end:]
    text = replace_once(text,
        "        } else if (report_id == PS4AuthReport::PS4_SET_AUTH_PAYLOAD) {\n",
        "        } else if (report_id == PS4AuthReport::PS4_SET_AUTH_PAYLOAD) {\n"
        "            // Consoles send challenges even when no provider is configured.\n"
        "            if (ps4AuthData == nullptr || ps4AuthDriver == nullptr) return;\n")
    text = replace_once(text,
        "            nonce_page = buffer[1];\n",
        "            nonce_page = buffer[1];\n            if (nonce_page > 4) return;\n")
    text = replace_once(text,
        "            memcpy(&ps4Features, buffer, bufsize);",
        "            memcpy(&ps4Features, buffer, MIN(bufsize, sizeof(ps4Features)));")
    if path.read_text() != text:
        path.write_text(text)

