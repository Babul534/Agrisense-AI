"""
verify_data_isolation.py

Automated End-to-End Verification of AgriSense Multi-Tenant Data Isolation.

Performs the mandatory Step 3 verification:
1. Log in / register as User A ("Farmer Alice").
2. Create Farm A ("Alice's Organic Vineyard").
3. Add Field A to Farm A.
4. Verify User A sees Farm A.
5. Log out / register as User B ("Farmer Bob").
6. Verify User B does NOT see User A's farm in GET /farms.
7. Attempt direct access to User A's farm_id with User B's credentials:
   - GET /farms/{farm_a_id} -> Expect 403 Forbidden
   - GET /farms/{farm_a_id}/fields -> Expect 403 Forbidden
   - POST /farms/{farm_a_id}/fields -> Expect 403 Forbidden
   - DELETE /farms/{farm_a_id} -> Expect 403 Forbidden
   - POST /decisions/run with User A's field_id -> Expect 403 Forbidden
8. Verify unauthenticated requests return 401 Unauthorized.
"""

import json
import sys
import urllib.error
import urllib.request

BASE_URL = "http://127.0.0.1:8000"


def http_request(method: str, path: str, token: str = None, body: dict = None):
    url = f"{BASE_URL}{path}"
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            content = resp.read().decode("utf-8")
            return resp.status, json.loads(content) if content else {}
    except urllib.error.HTTPError as e:
        content = e.read().decode("utf-8")
        try:
            parsed = json.loads(content)
        except Exception:
            parsed = content
        return e.code, parsed
    except Exception as e:
        return 500, {"error": str(e)}


def register_or_login(email: str, password: str, full_name: str):
    # Try register first
    status, body = http_request("POST", "/auth/register", body={
        "email": email,
        "password": password,
        "full_name": full_name,
    })
    if status == 201:
        return body["access_token"], body["user_id"]

    # If already exists (409), login
    status, body = http_request("POST", "/auth/login", body={
        "email": email,
        "password": password,
    })
    if status == 200:
        return body["access_token"], body["user_id"]

    raise RuntimeError(f"Failed to auth {email}: {status} {body}")


def main():
    print("======================================================================")
    print("       AGRISENSE AI — MULTI-TENANT DATA ISOLATION VERIFICATION        ")
    print("======================================================================\n")

    # ──────────────────────────────────────────────────────────────────
    # PART 1: User A Setup
    # ──────────────────────────────────────────────────────────────────
    print("[1] AUTHENTICATING USER A (Farmer Alice)")
    token_a, user_a_id = register_or_login("alice.vineyard@example.com", "SecurePass123!", "Farmer Alice")
    print(f"    User A Authenticated. User ID: {user_a_id}")

    print("\n[2] USER A CREATES A FARM")
    status, farm_a = http_request("POST", "/farms", token=token_a, body={
        "owner_name": "Alice's Organic Vineyard",
        "location": "Nashik, Maharashtra",
        "fields": []
    })
    assert status == 201, f"Expected 201 Created, got {status}: {farm_a}"
    farm_a_id = farm_a["farm_id"]
    print(f"    Status: {status} Created")
    print(f"    Farm Created: id='{farm_a_id}', owner='{farm_a['owner_name']}', location='{farm_a['location']}', user_id='{farm_a.get('user_id')}'")

    print("\n[3] USER A ADDS A FIELD TO HER FARM")
    status, updated_farm_a = http_request("POST", f"/farms/{farm_a_id}/fields", token=token_a, body={
        "field_id": f"field_alice_{farm_a_id[:8]}",
        "crop_type": "grape",
        "sowing_date": "2026-06-01",
        "soil_type": "loamy",
    })
    assert status == 201, f"Expected 201 Created, got {status}: {updated_farm_a}"
    field_a_id = updated_farm_a["fields"][0]["field_id"]
    print(f"    Status: {status} Created")
    print(f"    Field Added: id='{field_a_id}', crop='{updated_farm_a['fields'][0]['crop_type']}'")

    print("\n[4] USER A LISTS HER FARMS (GET /farms)")
    status, user_a_farms = http_request("GET", "/farms", token=token_a)
    assert status == 200, f"Expected 200 OK, got {status}: {user_a_farms}"
    farm_ids_for_a = [f["farm_id"] for f in user_a_farms]
    print(f"    Status: {status} OK")
    print(f"    User A sees {len(user_a_farms)} farm(s): {[f['owner_name'] for f in user_a_farms]}")
    assert farm_a_id in farm_ids_for_a, "User A's farm must be present in User A's list"

    # ──────────────────────────────────────────────────────────────────
    # PART 2: User B Setup & Isolation Check
    # ──────────────────────────────────────────────────────────────────
    print("\n[5] AUTHENTICATING USER B (Farmer Bob)")
    token_b, user_b_id = register_or_login("bob.corn@example.com", "SecurePass123!", "Farmer Bob")
    print(f"    User B Authenticated. User ID: {user_b_id}")

    print("\n[6] USER B LISTS FARMS (GET /farms)")
    status, user_b_farms = http_request("GET", "/farms", token=token_b)
    assert status == 200, f"Expected 200 OK, got {status}: {user_b_farms}"
    farm_ids_for_b = [f["farm_id"] for f in user_b_farms]
    print(f"    Status: {status} OK")
    print(f"    User B sees {len(user_b_farms)} farm(s): {[f['owner_name'] for f in user_b_farms]}")

    # CRITICAL CHECK 1: User B MUST NOT see User A's farm
    if farm_a_id not in farm_ids_for_b:
        print(f"    >>> PASS: User A's farm ('{farm_a_id}') is NOT visible to User B!")
    else:
        print(f"    >>> FAIL: LEAK DETECTED! User A's farm was visible to User B!")
        sys.exit(1)

    # ──────────────────────────────────────────────────────────────────
    # PART 3: Cross-Tenant Security Attacks / Direct Access Checks
    # ──────────────────────────────────────────────────────────────────
    print("\n[7] SECURITY CHECK: USER B ATTEMPTS DIRECT ACCESS TO USER A's FARM (GET /farms/{farm_a_id})")
    status, body = http_request("GET", f"/farms/{farm_a_id}", token=token_b)
    print(f"    Status Code : {status}")
    print(f"    Response Body: {body}")
    assert status == 403, f"Expected 403 Forbidden, got {status}"
    print(f"    >>> PASS: Direct access correctly rejected with 403 Forbidden!")

    print("\n[8] SECURITY CHECK: USER B ATTEMPTS TO LIST FIELDS ON USER A's FARM (GET /farms/{farm_a_id}/fields)")
    status, body = http_request("GET", f"/farms/{farm_a_id}/fields", token=token_b)
    print(f"    Status Code : {status}")
    print(f"    Response Body: {body}")
    assert status == 403, f"Expected 403 Forbidden, got {status}"
    print(f"    >>> PASS: Accessing fields correctly rejected with 403 Forbidden!")

    print("\n[9] SECURITY CHECK: USER B ATTEMPTS TO ADD FIELD TO USER A's FARM (POST /farms/{farm_a_id}/fields)")
    status, body = http_request("POST", f"/farms/{farm_a_id}/fields", token=token_b, body={
        "crop_type": "corn",
        "sowing_date": "2026-06-01",
        "soil_type": "sandy"
    })
    print(f"    Status Code : {status}")
    print(f"    Response Body: {body}")
    assert status == 403, f"Expected 403 Forbidden, got {status}"
    print(f"    >>> PASS: Modifying foreign farm correctly rejected with 403 Forbidden!")

    print("\n[10] SECURITY CHECK: USER B ATTEMPTS TO DELETE USER A's FARM (DELETE /farms/{farm_a_id})")
    status, body = http_request("DELETE", f"/farms/{farm_a_id}", token=token_b)
    print(f"    Status Code : {status}")
    print(f"    Response Body: {body}")
    assert status == 403, f"Expected 403 Forbidden, got {status}"
    print(f"    >>> PASS: Deleting foreign farm correctly rejected with 403 Forbidden!")

    print("\n[11] SECURITY CHECK: USER B ATTEMPTS TO TRIGGER DECISION ON USER A's FIELD (POST /decisions/run)")
    status, body = http_request("POST", "/decisions/run", token=token_b, body={
        "field_id": field_a_id,
        "crop_type": "grape"
    })
    print(f"    Status Code : {status}")
    print(f"    Response Body: {body}")
    assert status == 403, f"Expected 403 Forbidden, got {status}"
    print(f"    >>> PASS: Running decision on foreign field correctly rejected with 403 Forbidden!")

    # ──────────────────────────────────────────────────────────────────
    # PART 4: Unauthenticated Request Checks
    # ──────────────────────────────────────────────────────────────────
    print("\n[12] SECURITY CHECK: UNAUTHENTICATED CALL (NO TOKEN) TO GET /farms")
    status, body = http_request("GET", "/farms", token=None)
    print(f"    Status Code : {status}")
    print(f"    Response Body: {body}")
    assert status == 401, f"Expected 401 Unauthorized, got {status}"
    print(f"    >>> PASS: Unauthenticated call correctly rejected with 401 Unauthorized!")

    print("\n[13] CLEANUP: USER A DELETES HER TEST FARM")
    status, _ = http_request("DELETE", f"/farms/{farm_a_id}", token=token_a)
    print(f"    Cleanup Status Code: {status}")

    print("\n======================================================================")
    print("      ALL MULTI-TENANT ISOLATION AND 403 FORBIDDEN CHECKS PASSED!     ")
    print("======================================================================")


if __name__ == "__main__":
    main()
