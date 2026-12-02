"""端到端接口测试脚本：登录 -> 记录 -> 生成周报 -> 统计 -> 导出。

用法: python test_api.py
可用环境变量 API_BASE 指定服务地址（如 API_BASE=http://127.0.0.1:8001）
"""
import json
import os
import sys

import httpx

BASE = os.getenv("API_BASE", "http://127.0.0.1:8000")


def main():
    c = httpx.Client(base_url=BASE, timeout=120)

    # 1. 微信登录（开发模式）
    r = c.post("/api/auth/login", json={"code": "testuser001", "nickname": "测试用户"})
    assert r.status_code == 200, r.text
    token = r.json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    print("[OK] 微信登录(开发模式)")

    # 清理该测试用户的历史测试数据，保证用例可重复执行
    for rec in c.get("/api/records", headers=h).json():
        c.delete(f"/api/records/{rec['id']}", headers=h)
    for rep in c.get("/api/reports", headers=h).json()["items"]:
        c.delete(f"/api/reports/{rep['id']}", headers=h)
    print("[OK] 清理历史测试数据")

    # 2. 创建本周工作记录
    records = [
        {"record_date": "2026-11-02", "content": "完成用户登录模块开发，联调微信授权接口", "task_type": "开发", "source": "text"},
        {"record_date": "2026-11-02", "content": "修复周报生成接口超时的问题", "task_type": "测试", "source": "text"},
        {"record_date": "2026-11-03", "content": "参加周报系统需求评审会议", "task_type": "会议", "source": "voice"},
        {"record_date": "2026-11-04", "content": "编写小程序端统计看板页面", "task_type": "开发", "source": "text"},
        {"record_date": "2026-11-05", "content": "优化 LLM 提示词，提升生成质量", "task_type": "开发", "source": "text"},
    ]
    ids = []
    for rec in records:
        r = c.post("/api/records", json=rec, headers=h)
        assert r.status_code == 200, r.text
        ids.append(r.json()["id"])
    print(f"[OK] 创建 {len(ids)} 条工作记录")

    # 3. 查询记录
    r = c.get("/api/records", params={"start": "2026-11-02", "end": "2026-11-08"}, headers=h)
    assert r.status_code == 200 and len(r.json()) == 5, r.text
    print("[OK] 查询工作记录")

    # 4. 获取模板列表
    r = c.get("/api/templates", headers=h)
    tpls = r.json()
    assert len(tpls) == 3, r.text
    print(f"[OK] 模板列表: {[t['code'] for t in tpls]}")

    # 5. 生成周报（未配置 API Key，应走本地兜底生成）
    for code in ["internet", "okr"]:
        r = c.post("/api/reports/generate", json={"week_start": "2026-11-02", "template_code": code}, headers=h)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "本周工作概览" in data["content"] or "##" in data["content"], data["content"][:200]
        print(f"[OK] 生成周报[{code}] id={data['id']}, 长度={len(data['content'])}")
        print(f"    内容预览: {data['content'][:80].replace(chr(10), ' ')}...")

    # 6. 编辑并定稿（风格学习反馈数据）
    r = c.get("/api/reports", headers=h)
    report_id = r.json()["items"][0]["id"]
    r = c.put(f"/api/reports/{report_id}", json={"status": "final", "content": "## 本周工作概览\n- 整体按计划推进\n\n## 重点项目进展\n- 完成登录模块开发\n\n## 下周计划\n- 上线测试环境"}, headers=h)
    assert r.status_code == 200, r.text
    print("[OK] 编辑并定稿周报")

    # 7. 历史周报搜索
    r = c.get("/api/reports", params={"keyword": "登录"}, headers=h)
    assert r.status_code == 200, r.text
    print(f"[OK] 历史周报搜索: total={r.json()['total']}")

    # 8. 周检查接口
    r = c.get("/api/reports/check/2026-11-02", headers=h)
    assert r.status_code == 200 and r.json()["record_count"] == 5, r.text
    print("[OK] 周报检查接口")

    # 9. 统计看板
    r = c.get("/api/stats/dashboard", headers=h)
    d = r.json()
    assert d["record_count"] == 5 and d["total_reports"] == 2, d
    print(f"[OK] 统计看板: 本周记录={d['record_count']}, 周报数={d['report_count']}, 类型分布={d['task_type_distribution']}")
    print(f"    近7天趋势: {[(x['date'][-5:], x['count']) for x in d['daily_trend']]}")

    # 10. Word 导出
    r = c.get(f"/api/reports/{report_id}/export", headers=h)
    assert r.status_code == 200 and r.content[:2] == b"PK", "导出文件不是有效的 docx"
    with open("export_test.docx", "wb") as f:
        f.write(r.content)
    print(f"[OK] Word 导出: {len(r.content)} 字节 -> export_test.docx")

    # 11. 风格设置
    r = c.put("/api/users/me/style", json={"detail_level": "detailed", "tone": "professional", "custom_terms": "迭代,里程碑,灰度"}, headers=h)
    assert r.status_code == 200, r.text
    print("[OK] 个人风格设置")

    # 12. 管理员接口
    r = c.post("/api/auth/admin/login", json={"username": "admin", "password": "admin123"})
    at = r.json()["token"]
    ah = {"Authorization": f"Bearer {at}"}
    r = c.get("/api/admin/users", headers=ah)
    assert r.status_code == 200 and r.json()["total"] >= 2, r.text
    print(f"[OK] 管理端用户列表: total={r.json()['total']}")
    r = c.get("/api/admin/configs", headers=ah)
    assert r.status_code == 200 and len(r.json()) == 10, r.text
    print("[OK] 管理端系统配置")
    r = c.get("/api/stats/admin/overview", headers=ah)
    assert r.status_code == 200, r.text
    print(f"[OK] 管理端全站统计: 用户={r.json()['user_count']}, 记录={r.json()['record_count']}, 周报={r.json()['report_count']}")

    # 13. 删除记录（清理测试数据的一部分）
    r = c.delete(f"/api/records/{ids[0]}", headers=h)
    assert r.status_code == 200, r.text
    print("[OK] 删除记录")

    # 14. 语音识别接口（未配置讯飞参数时应返回 400 提示，配置后可真实转写）
    r = c.post("/api/records/recognize", headers=h,
               files={"file": ("test.mp3", b"not-a-real-mp3", "audio/mpeg")})
    assert r.status_code == 400, r.text
    print(f"[OK] 语音识别接口: {r.json()['detail']}")

    print("\n全部接口测试通过!")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        print(f"\n[FAIL] {e}", file=sys.stderr)
        sys.exit(1)
