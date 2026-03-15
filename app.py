"""AI Video Pipeline — 웹 GUI (Flask)."""

import os
import sys
import json
import importlib
import io
from contextlib import redirect_stdout
from pathlib import Path

from flask import Flask, render_template_string, request, jsonify

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

app = Flask(__name__)

# ── .env 로드 ──
def load_env():
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ[k.strip()] = v.strip().strip('"').strip("'")

load_env()

HTML = """
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI 숏폼 영상 자동화</title>
<style>
  * { margin:0; padding:0; box-sizing:border-box; }
  body { font-family: -apple-system, 'SF Pro Display', sans-serif;
         background: #0f0f1a; color: #e2e8f0; min-height: 100vh; }
  .container { max-width: 880px; margin: 0 auto; padding: 32px 20px; }
  h1 { font-size: 28px; font-weight: 700; margin-bottom: 4px; }
  .sub { color: #94a3b8; font-size: 14px; margin-bottom: 28px; }

  .card { background: #1a1a2e; border-radius: 12px; padding: 20px;
          margin-bottom: 16px; border: 1px solid #2a2a3d; }
  .card h2 { font-size: 16px; font-weight: 600; margin-bottom: 14px;
             color: #a78bfa; }

  label { display: block; font-size: 12px; color: #94a3b8;
          margin-bottom: 4px; font-weight: 500; }
  input, select { width: 100%; padding: 10px 12px; border-radius: 8px;
                  border: 1px solid #2a2a3d; background: #12121f;
                  color: #e2e8f0; font-size: 14px; margin-bottom: 10px;
                  font-family: 'SF Mono', monospace; }
  input:focus, select:focus { outline: none; border-color: #7c3aed; }

  .row { display: flex; gap: 12px; }
  .row > * { flex: 1; }

  .btn { padding: 10px 20px; border-radius: 8px; border: none;
         font-size: 14px; font-weight: 600; cursor: pointer;
         transition: all 0.15s; font-family: inherit; }
  .btn:hover { transform: translateY(-1px); }
  .btn:active { transform: translateY(0); }
  .btn-primary { background: #7c3aed; color: white; }
  .btn-primary:hover { background: #6d28d9; }
  .btn-secondary { background: #2a2a3d; color: #e2e8f0; }
  .btn-secondary:hover { background: #3a3a4d; }
  .btn-sm { padding: 8px 14px; font-size: 13px; }

  .stages { display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px;
            margin-bottom: 12px; }
  .stages .btn { width: 100%; text-align: center; }

  .btn-run-all { width: 100%; padding: 14px; font-size: 16px;
                 background: linear-gradient(135deg, #7c3aed, #a855f7);
                 color: white; border: none; border-radius: 10px;
                 cursor: pointer; font-weight: 700; }
  .btn-run-all:hover { opacity: 0.9; }

  #log { background: #0a0a14; border-radius: 8px; padding: 16px;
         font-family: 'SF Mono', 'Menlo', monospace; font-size: 13px;
         line-height: 1.6; color: #a5b4fc; min-height: 260px;
         max-height: 400px; overflow-y: auto; white-space: pre-wrap;
         border: 1px solid #1a1a2e; }

  .status-bar { display: flex; gap: 8px; align-items: center;
                margin-top: 8px; }
  .status-dot { width: 8px; height: 8px; border-radius: 50%;
                background: #4ade80; }
  .status-dot.busy { background: #facc15; animation: pulse 1s infinite; }
  @keyframes pulse { 50% { opacity: 0.5; } }

  .msg { padding: 8px 12px; border-radius: 6px; font-size: 13px;
         margin-top: 8px; }
  .msg-ok { background: #065f46; color: #6ee7b7; }
  .msg-err { background: #7f1d1d; color: #fca5a5; }

  .accordion { cursor: pointer; user-select: none; }
  .accordion-body { display: none; padding-top: 14px; }
  .accordion.open .accordion-body { display: block; }
</style>
</head>
<body>
<div class="container">
  <h1>AI 숏폼 영상 자동화</h1>
  <p class="sub">기획 → 이미지 → 영상 → 보이스 → 편집 → 업로드</p>

  <!-- API 키 -->
  <div class="card accordion" onclick="this.classList.toggle('open')">
    <h2>🔑 API 키 설정 <span style="float:right;font-size:12px;color:#64748b">클릭하여 펼치기</span></h2>
    <div class="accordion-body" onclick="event.stopPropagation()">
      <div class="row">
        <div><label>Anthropic (기획)</label>
          <input type="password" id="key_anthropic" placeholder="sk-ant-..."></div>
        <div><label>fal.ai (이미지/영상)</label>
          <input type="password" id="key_fal" placeholder="fal key..."></div>
        <div><label>ElevenLabs (보이스)</label>
          <input type="password" id="key_eleven" placeholder="eleven key..."></div>
      </div>
      <button class="btn btn-secondary btn-sm" onclick="saveKeys()">키 저장 & 적용</button>
      <span id="key_msg"></span>
    </div>
  </div>

  <!-- 프로젝트 -->
  <div class="card">
    <h2>📁 프로젝트</h2>
    <div class="row">
      <div style="flex:3"><label>주제</label>
        <input id="topic" value="쥬베룩 피부 시술 효과" placeholder="영상 주제"></div>
      <div style="flex:1"><label>템플릿</label>
        <select id="template"><option value="medical">medical</option>
          <option value="general">general</option></select></div>
      <div style="flex:1;display:flex;align-items:flex-end">
        <button class="btn btn-primary" style="width:100%;margin-bottom:10px" onclick="createProject()">생성</button></div>
    </div>
    <div class="row">
      <div style="flex:4"><label>프로젝트 선택</label>
        <select id="project"></select></div>
      <div style="flex:1;display:flex;align-items:flex-end;gap:6px">
        <button class="btn btn-secondary btn-sm" style="margin-bottom:10px" onclick="refreshProjects()">새로고침</button>
        <button class="btn btn-secondary btn-sm" style="margin-bottom:10px" onclick="getStatus()">상태</button></div>
    </div>
  </div>

  <!-- 파이프라인 -->
  <div class="card">
    <h2>▶ 파이프라인</h2>
    <div class="stages">
      <button class="btn btn-secondary" onclick="runStage(1)">1. 기획</button>
      <button class="btn btn-secondary" onclick="runStage(2)">2. 이미지</button>
      <button class="btn btn-secondary" onclick="runStage(3)">3. 영상</button>
      <button class="btn btn-secondary" onclick="runStage(4)">4. 보이스</button>
      <button class="btn btn-secondary" onclick="runStage(5)">5. 편집</button>
    </div>
    <button class="btn-run-all" onclick="runAll()">▶ 전체 파이프라인 실행</button>
  </div>

  <!-- 로그 -->
  <div class="card">
    <h2>📋 로그</h2>
    <div id="log">AI 숏폼 영상 자동화 파이프라인 준비 완료.
API 키를 설정하고 프로젝트를 생성하세요.</div>
    <div class="status-bar">
      <div class="status-dot" id="statusDot"></div>
      <span style="font-size:12px;color:#64748b" id="statusText">대기 중</span>
    </div>
  </div>
</div>

<script>
const log = document.getElementById('log');
const dot = document.getElementById('statusDot');
const stxt = document.getElementById('statusText');

function addLog(msg) { log.textContent += '\\n' + msg; log.scrollTop = log.scrollHeight; }
function setBusy(t) { dot.classList.add('busy'); stxt.textContent = t; }
function setIdle() { dot.classList.remove('busy'); stxt.textContent = '대기 중'; }

async function api(url, body={}) {
  const r = await fetch(url, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  return r.json();
}

async function saveKeys() {
  const d = await api('/api/save_keys', {
    anthropic: document.getElementById('key_anthropic').value,
    fal: document.getElementById('key_fal').value,
    eleven: document.getElementById('key_eleven').value,
  });
  document.getElementById('key_msg').innerHTML = '<span class="msg msg-ok">' + d.msg + '</span>';
}

async function refreshProjects() {
  const d = await api('/api/projects');
  const sel = document.getElementById('project');
  sel.innerHTML = d.projects.map(p => '<option value="'+p+'">'+p+'</option>').join('');
}

async function createProject() {
  const topic = document.getElementById('topic').value;
  const tpl = document.getElementById('template').value;
  setBusy('프로젝트 생성 중...');
  const d = await api('/api/create', {topic, template: tpl});
  addLog(d.msg);
  await refreshProjects();
  if(d.project_id) document.getElementById('project').value = d.project_id;
  setIdle();
}

async function getStatus() {
  const pid = document.getElementById('project').value;
  if(!pid) return;
  const d = await api('/api/status', {project_id: pid});
  addLog('\\n' + d.result);
}

async function runStage(n) {
  const pid = document.getElementById('project').value;
  if(!pid) { alert('프로젝트를 선택하세요'); return; }
  const names = {1:'기획',2:'이미지',3:'영상',4:'보이스',5:'편집'};
  setBusy(names[n] + ' 실행 중...');
  addLog('\\n▶ ' + names[n] + ' 시작...');
  const d = await api('/api/run_stage', {project_id: pid, stage: n});
  addLog(d.result);
  setIdle();
}

async function runAll() {
  const pid = document.getElementById('project').value;
  if(!pid) { alert('프로젝트를 선택하세요'); return; }
  setBusy('전체 파이프라인 실행 중...');
  addLog('\\n' + '='.repeat(50) + '\\n전체 파이프라인 시작: ' + pid);
  for(let i=1; i<=5; i++) {
    const names = {1:'기획',2:'이미지',3:'영상',4:'보이스',5:'편집'};
    stxt.textContent = names[i] + ' 실행 중...';
    addLog('\\n▶ Stage ' + i + ': ' + names[i]);
    const d = await api('/api/run_stage', {project_id: pid, stage: i});
    addLog(d.result);
    if(d.result.includes('실패')) { addLog('\\n파이프라인 중단'); break; }
  }
  addLog('\\n' + '='.repeat(50) + '\\n완료!');
  setIdle();
}

// 초기 로드
refreshProjects();
</script>
</body>
</html>
"""


# ── API 엔드포인트 ──

@app.route("/")
def index():
    return render_template_string(HTML)


@app.route("/api/save_keys", methods=["POST"])
def api_save_keys():
    data = request.json
    lines = []
    mapping = {"anthropic": "ANTHROPIC_API_KEY", "fal": "FAL_KEY", "eleven": "ELEVENLABS_API_KEY"}
    for short, env_key in mapping.items():
        val = data.get(short, "").strip()
        if val:
            os.environ[env_key] = val
            lines.append(f'{env_key}="{val}"')

    if lines:
        (ROOT / ".env").write_text("\n".join(lines) + "\n")
        return jsonify(msg="API 키 저장 완료!")
    return jsonify(msg="입력된 키가 없습니다.")


@app.route("/api/projects", methods=["POST"])
def api_projects():
    from src.manifest import list_projects
    return jsonify(projects=[p["project_id"] for p in list_projects()])


@app.route("/api/create", methods=["POST"])
def api_create():
    data = request.json
    topic = data.get("topic", "").strip()
    template = data.get("template", "general")
    if not topic:
        return jsonify(msg="주제를 입력하세요.", project_id="")
    try:
        from src.manifest import generate_project_id, init_project
        pid = generate_project_id(topic)
        init_project(pid, template, topic)
        return jsonify(msg=f"프로젝트 생성: {pid}", project_id=pid)
    except Exception as e:
        return jsonify(msg=f"오류: {e}", project_id="")


@app.route("/api/status", methods=["POST"])
def api_status():
    pid = request.json.get("project_id", "")
    if not pid:
        return jsonify(result="프로젝트를 선택하세요.")
    try:
        from src.manifest import load_manifest
        m = load_manifest(pid)
        lines = [
            f"프로젝트: {m.project_id}",
            f"템플릿: {m.template}",
            f"단계: {m.stage.value}",
            f"주제: {m.planning.topic}",
            f"샷 수: {len(m.planning.shots)}",
        ]
        for s in m.planning.shots:
            img = "O" if s.image_path else "-"
            vid = "O" if s.video_path else "-"
            voc = "O" if s.voice_path else "-"
            lines.append(f"  #{s.shot_id} [{img}/{vid}/{voc}] {s.description[:40]}")
        return jsonify(result="\n".join(lines))
    except Exception as e:
        return jsonify(result=f"오류: {e}")


@app.route("/api/run_stage", methods=["POST"])
def api_run_stage():
    data = request.json
    pid = data.get("project_id", "")
    stage = data.get("stage", 0)

    modules = {
        1: "src.stages.s01_planning",
        2: "src.stages.s02_image_gen",
        3: "src.stages.s03_video_gen",
        4: "src.stages.s04_voice",
        5: "src.stages.s05_editing",
    }

    mod_path = modules.get(stage)
    if not mod_path:
        return jsonify(result=f"잘못된 스테이지: {stage}")

    try:
        mod = importlib.import_module(mod_path)
        buf = io.StringIO()
        with redirect_stdout(buf):
            mod.run(pid)
        return jsonify(result=buf.getvalue())
    except Exception as e:
        return jsonify(result=f"실패: {e}")


def run_web():
    """웹 브라우저 모드로 실행."""
    print("\n  AI 숏폼 영상 자동화 파이프라인")
    print("  http://127.0.0.1:7860\n")
    app.run(host="127.0.0.1", port=7860, debug=False)


def run_native():
    """macOS 네이티브 창 모드로 실행."""
    import threading
    import webview

    # Flask를 백그라운드 스레드에서 실행
    threading.Thread(
        target=lambda: app.run(host="127.0.0.1", port=7860, debug=False),
        daemon=True,
    ).start()

    import time
    time.sleep(1)

    # 네이티브 창 열기
    webview.create_window(
        "AI 숏폼 영상 자동화",
        "http://127.0.0.1:7860",
        width=920,
        height=750,
        resizable=True,
        min_size=(700, 500),
    )
    webview.start()


if __name__ == "__main__":
    if "--web" in sys.argv:
        run_web()
    else:
        run_native()
