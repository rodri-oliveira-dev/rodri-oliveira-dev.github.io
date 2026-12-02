#!/usr/bin/env python3
"""Call the local ZAP API from inside its container, without a published port."""

import json
import pathlib
import sys
import urllib.parse
import urllib.request


def main(action):
    if action == "rootcert":
        request = urllib.request.Request("http://127.0.0.1:8080/OTHER/core/other/rootcert/",
                                         headers={"X-ZAP-API-Key": "dast-local-only"})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(request, timeout=8) as response:
            certificate = response.read(32768)
        if not certificate.startswith(b"-----BEGIN CERTIFICATE-----"):
            raise RuntimeError("ZAP root certificate is missing")
        pathlib.Path("/zap/wrk/zap-root-ca.pem").write_bytes(certificate)
        return
    path = "core/view/version" if action == "version" else "automation/action/endDelayJob"
    request = urllib.request.Request("http://127.0.0.1:8080/JSON/" + path + "/",
                                     headers={"X-ZAP-API-Key": "dast-local-only"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=8) as response:
        result = json.load(response)
    if "code" in result and "message" in result:
        raise RuntimeError("ZAP API control failed")
    print(json.dumps(result))


if __name__ == "__main__":
    main(sys.argv[1])
