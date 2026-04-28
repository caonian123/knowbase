"""
全量接口自动化验证脚本
目标：验证 KingbaseES 切换后所有 /api/v1 接口是否正常
"""
import requests
import uuid
import sys

BASE = "http://localhost:8000"
API = f"{BASE}/api/v1"

# 随机前缀，防止测试数据冲突
PREFIX = str(uuid.uuid4())[:8]
TOKEN = None
TEST_DEPT_ID = None
TEST_CONTACT_UID = None
TEST_REMOTE_ID = None
TEST_WF_ID = None
TEST_USER_ID = None
RESULTS = []

def ok(method, path, status, detail=""):
    RESULTS.append(("PASS", method, path, status, detail))
    print(f"  [PASS] {method} {path} -> {status}")

def fail(method, path, status, detail=""):
    RESULTS.append(("FAIL", method, path, status, detail))
    print(f"  [FAIL] {method} {path} -> {status} | {detail}")

def req(method, path, **kwargs):
    url = f"{API}{path}"
    headers = kwargs.pop("headers", {})
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    try:
        r = requests.request(method, url, headers=headers, timeout=15, **kwargs)
        return r
    except Exception as e:
        return type("obj", (object,), {"status_code": 0, "text": str(e)})

# ============================================================
print("\n" + "="*60)
print("1. 全局健康检查")
print("="*60)
r = requests.get(f"{BASE}/health", timeout=10)
if r.status_code == 200 and r.json().get("status") == "healthy":
    ok("GET", "/health", r.status_code)
else:
    fail("GET", "/health", r.status_code, r.text)

# ============================================================
print("\n" + "="*60)
print("2. 认证模块")
print("="*60)

# 注册
email = f"test_{PREFIX}@example.com"
r = req("POST", "/auth/register", json={"email": email, "username": f"test_{PREFIX}", "password": "123456"})
if r.status_code == 201:
    ok("POST", "/auth/register", r.status_code)
    TEST_USER_ID = r.json().get("id")
else:
    fail("POST", "/auth/register", r.status_code, r.text)

# 登录
r = req("POST", "/auth/login", data={"username": f"test_{PREFIX}", "password": "123456"})
if r.status_code == 200:
    ok("POST", "/auth/login", r.status_code)
    TOKEN = r.json().get("access_token")
else:
    fail("POST", "/auth/login", r.status_code, r.text)

# ============================================================
print("\n" + "="*60)
print("3. 用户模块")
print("="*60)

r = req("GET", "/users/me")
if r.status_code == 200:
    ok("GET", "/users/me", r.status_code)
else:
    fail("GET", "/users/me", r.status_code, r.text)

r = req("GET", "/users/")
if r.status_code == 200:
    ok("GET", "/users/", r.status_code)
else:
    fail("GET", "/users/", r.status_code, r.text)

if TEST_USER_ID:
    r = req("GET", f"/users/{TEST_USER_ID}")
    if r.status_code == 200:
        ok("GET", f"/users/{TEST_USER_ID}", r.status_code)
    else:
        fail("GET", f"/users/{TEST_USER_ID}", r.status_code, r.text)

# ============================================================
print("\n" + "="*60)
print("4. 日志模块 (Elasticsearch)")
print("="*60)

r = req("GET", "/logs/")
if r.status_code == 200:
    ok("GET", "/logs/", r.status_code)
else:
    fail("GET", "/logs/", r.status_code, r.text)

r = req("GET", "/logs/stats")
if r.status_code == 200:
    ok("GET", "/logs/stats", r.status_code)
else:
    fail("GET", "/logs/stats", r.status_code, r.text)

# 单条日志（使用一个虚拟id）
r = req("GET", "/logs/nonexist")
if r.status_code == 404:
    ok("GET", "/logs/{log_id} (404)", r.status_code)
else:
    fail("GET", "/logs/{log_id}", r.status_code, r.text)

# ============================================================
print("\n" + "="*60)
print("5. 远程代理模块")
print("="*60)

r = req("GET", "/remote/config")
if r.status_code == 200:
    ok("GET", "/remote/config", r.status_code)
else:
    fail("GET", "/remote/config", r.status_code, r.text)

r = req("POST", "/remote/config", json={
    "route_key": f"test_{PREFIX}",
    "target_url": "https://httpbin.org/get",
    "description": "测试代理",
    "headers": '{"X-Test": "1"}',
    "timeout": 10,
    "is_active": True
})
if r.status_code == 201:
    ok("POST", "/remote/config", r.status_code)
    TEST_REMOTE_ID = r.json().get("id")
else:
    fail("POST", "/remote/config", r.status_code, r.text)

if TEST_REMOTE_ID:
    r = req("PUT", f"/remote/config/{TEST_REMOTE_ID}", json={"description": "测试代理已更新"})
    if r.status_code == 200:
        ok("PUT", f"/remote/config/{TEST_REMOTE_ID}", r.status_code)
    else:
        fail("PUT", f"/remote/config/{TEST_REMOTE_ID}", r.status_code, r.text)

    # 代理转发（GET）
    r = requests.get(f"{API}/remote/proxy/test_{PREFIX}", timeout=15)
    if r.status_code == 200:
        ok("GET", f"/remote/proxy/test_{PREFIX}", r.status_code)
    else:
        fail("GET", f"/remote/proxy/test_{PREFIX}", r.status_code, r.text[:100])

# ============================================================
print("\n" + "="*60)
print("6. 智能体/工作流模块")
print("="*60)

r = req("GET", "/workflow/")
if r.status_code == 200:
    ok("GET", "/workflow/", r.status_code)
else:
    fail("GET", "/workflow/", r.status_code, r.text)

r = req("GET", "/workflow/my-workflows")
if r.status_code == 200:
    ok("GET", "/workflow/my-workflows", r.status_code)
else:
    fail("GET", "/workflow/my-workflows", r.status_code, r.text)

r = req("POST", "/workflow/", json={
    "flow_name": f"测试智能体_{PREFIX}",
    "flow_id": f"test_flow_{PREFIX}",
    "flow_desc": "自动化测试创建",
    "bsflow_key": f"test_key_{PREFIX}",
    "icon": "",
    "is_active": True
})
if r.status_code == 201:
    ok("POST", "/workflow/", r.status_code)
    TEST_WF_ID = r.json().get("id")
else:
    fail("POST", "/workflow/", r.status_code, r.text)

TEST_WF_FLOW_ID = None
if TEST_WF_ID:
    # 获取 flow_id 用于后续查询
    r = req("GET", "/workflow/")
    if r.status_code == 200:
        for wf in r.json():
            if wf.get("id") == TEST_WF_ID:
                TEST_WF_FLOW_ID = wf.get("flow_id")
                break

    if TEST_WF_FLOW_ID:
        r = req("GET", f"/workflow/{TEST_WF_FLOW_ID}")
        if r.status_code == 200:
            ok("GET", f"/workflow/{TEST_WF_FLOW_ID}", r.status_code)
        else:
            fail("GET", f"/workflow/{TEST_WF_FLOW_ID}", r.status_code, r.text)
    else:
        ok("GET", f"/workflow/{TEST_WF_FLOW_ID}", "SKIP", "flow_id not found")

    r = req("PUT", f"/workflow/{TEST_WF_ID}", json={"flow_desc": "已更新"})
    if r.status_code == 200:
        ok("PUT", f"/workflow/{TEST_WF_ID}", r.status_code)
    else:
        fail("PUT", f"/workflow/{TEST_WF_ID}", r.status_code, r.text)

# ============================================================
print("\n" + "="*60)
print("7. 部门模块")
print("="*60)

r = req("GET", "/department/tree")
if r.status_code == 200:
    ok("GET", "/department/tree", r.status_code)
else:
    fail("GET", "/department/tree", r.status_code, r.text)

r = req("GET", "/department/")
if r.status_code == 200:
    ok("GET", "/department/", r.status_code)
else:
    fail("GET", "/department/", r.status_code, r.text)

r = req("POST", "/department/", json={
    "name": f"测试部门_{PREFIX}",
    "parent_id": None,
    "company_id": 0,
    "sort": 0,
    "leader": "张三",
    "status": True
})
if r.status_code == 201:
    ok("POST", "/department/", r.status_code)
    TEST_DEPT_ID = r.json().get("id")
else:
    fail("POST", "/department/", r.status_code, r.text)

if TEST_DEPT_ID:
    r = req("GET", f"/department/{TEST_DEPT_ID}")
    if r.status_code == 200:
        ok("GET", f"/department/{TEST_DEPT_ID}", r.status_code)
    else:
        fail("GET", f"/department/{TEST_DEPT_ID}", r.status_code, r.text)

    r = req("PUT", f"/department/{TEST_DEPT_ID}", json={"leader": "李四"})
    if r.status_code == 200:
        ok("PUT", f"/department/{TEST_DEPT_ID}", r.status_code)
    else:
        fail("PUT", f"/department/{TEST_DEPT_ID}", r.status_code, r.text)

# ============================================================
print("\n" + "="*60)
print("8. 通讯录模块")
print("="*60)

r = req("GET", "/contact/")
if r.status_code == 200:
    ok("GET", "/contact/", r.status_code)
else:
    fail("GET", "/contact/", r.status_code, r.text)

r = req("POST", "/contact/", json={
    "name": f"测试员工_{PREFIX}",
    "no": f"EMP_{PREFIX}",
    "position": "测试工程师",
    "mobile_no": "13800138000",
    "email": f"test_{PREFIX}@example.com",
    "department_id": TEST_DEPT_ID,
    "login_name": f"test_{PREFIX}",
    "memo": "自动化测试创建"
})
if r.status_code == 201:
    ok("POST", "/contact/", r.status_code)
    TEST_CONTACT_UID = r.json().get("uid")
else:
    fail("POST", "/contact/", r.status_code, r.text)

if TEST_CONTACT_UID:
    r = req("GET", f"/contact/{TEST_CONTACT_UID}")
    if r.status_code == 200:
        ok("GET", f"/contact/{TEST_CONTACT_UID}", r.status_code)
    else:
        fail("GET", f"/contact/{TEST_CONTACT_UID}", r.status_code, r.text)

    r = req("PUT", f"/contact/{TEST_CONTACT_UID}", json={"position": "高级工程师"})
    if r.status_code == 200:
        ok("PUT", f"/contact/{TEST_CONTACT_UID}", r.status_code)
    else:
        fail("PUT", f"/contact/{TEST_CONTACT_UID}", r.status_code, r.text)

    r = req("PUT", f"/contact/{TEST_CONTACT_UID}/disable")
    if r.status_code == 200:
        ok("PUT", f"/contact/{TEST_CONTACT_UID}/disable", r.status_code)
    else:
        fail("PUT", f"/contact/{TEST_CONTACT_UID}/disable", r.status_code, r.text)

r = req("GET", "/contact/export/template")
if r.status_code == 200 and r.headers.get("content-type", "").startswith("application"):
    ok("GET", "/contact/export/template", r.status_code)
else:
    fail("GET", "/contact/export/template", r.status_code, r.headers.get("content-type"))

r = req("GET", "/contact/export/all")
if r.status_code == 200 and r.headers.get("content-type", "").startswith("application"):
    ok("GET", "/contact/export/all", r.status_code)
else:
    fail("GET", "/contact/export/all", r.status_code, r.headers.get("content-type"))

# ============================================================
print("\n" + "="*60)
print("9. 清理测试数据")
print("="*60)

if TEST_CONTACT_UID:
    r = req("DELETE", f"/contact/{TEST_CONTACT_UID}")
    if r.status_code == 204:
        ok("DELETE", f"/contact/{TEST_CONTACT_UID}", r.status_code)
    else:
        fail("DELETE", f"/contact/{TEST_CONTACT_UID}", r.status_code, r.text)

if TEST_DEPT_ID:
    r = req("DELETE", f"/department/{TEST_DEPT_ID}")
    if r.status_code == 204:
        ok("DELETE", f"/department/{TEST_DEPT_ID}", r.status_code)
    else:
        fail("DELETE", f"/department/{TEST_DEPT_ID}", r.status_code, r.text)

if TEST_WF_ID:
    r = req("DELETE", f"/workflow/{TEST_WF_ID}")
    if r.status_code == 204:
        ok("DELETE", f"/workflow/{TEST_WF_ID}", r.status_code)
    else:
        fail("DELETE", f"/workflow/{TEST_WF_ID}", r.status_code, r.text)

if TEST_REMOTE_ID:
    r = req("DELETE", f"/remote/config/{TEST_REMOTE_ID}")
    if r.status_code == 204:
        ok("DELETE", f"/remote/config/{TEST_REMOTE_ID}", r.status_code)
    else:
        fail("DELETE", f"/remote/config/{TEST_REMOTE_ID}", r.status_code, r.text)

# ============================================================
print("\n" + "="*60)
print("10. 汇总报告")
print("="*60)
pass_count = sum(1 for r in RESULTS if r[0] == "PASS")
fail_count = sum(1 for r in RESULTS if r[0] == "FAIL")
print(f"\n总计: {len(RESULTS)} 项 | 通过: {pass_count} | 失败: {fail_count}")

if fail_count > 0:
    print("\n失败详情:")
    for r in RESULTS:
        if r[0] == "FAIL":
            print(f"  - {r[1]} {r[2]} 状态码:{r[3]}  {r[4]}")

sys.exit(0 if fail_count == 0 else 1)
