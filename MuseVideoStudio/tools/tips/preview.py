#!/usr/bin/env python3
# Vẽ thử vài khung tab Mẹo vặt bằng Chromium không màn hình (đồ họa phần mềm).
# Dùng: python3 preview.py OUT_DIR [--aspect 9:16] [--script file.json] [--at "1,2.5" | --segments "3,4@0.6"]
import argparse, base64, functools, http.server, json, os, subprocess, sys, threading, time
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
ap = argparse.ArgumentParser()
ap.add_argument('out'); ap.add_argument('--aspect', default='16:9'); ap.add_argument('--script', default=os.path.join(HERE, 'sample.json'))
ap.add_argument('--at', default=''); ap.add_argument('--segments', default=''); ap.add_argument('--only', type=int, default=None)
args = ap.parse_args(); os.makedirs(args.out, exist_ok=True)

b64 = lambda p: base64.b64encode(open(p, 'rb').read()).decode()
node = ("const P=require(%r),s=P.normalizeScript(require(%r));const tl=P.compile(s,{aspect:%r,only:%s});"
        "process.stdout.write(JSON.stringify({script:s,timeline:tl}))") % (os.path.join(ROOT, 'src/tips/plan.js'), os.path.abspath(args.script), args.aspect, 'null' if args.only is None else args.only)
cfg = json.loads(subprocess.check_output(['node', '-e', node]))
hdir = os.path.join(ROOT, 'src/tips/hands')
tex = os.path.join(ROOT, 'assets/env/textures/wood_plank_wall')
cfg['assets'] = {
    'hands': {'models': {n: b64(os.path.join(hdir, n + '.glb')) for n in ['grip-right', 'grip-left', 'pencil-right', 'pencil-left', 'pinch-right', 'pinch-left', 'press-right', 'press-left']},
              'meta': json.load(open(os.path.join(hdir, 'hands.json'))), 'skin': b64(os.path.join(hdir, 'skin.jpg'))},
    'font': b64(os.path.join(ROOT, 'assets/fonts/lexend.ttf')),
    'wall': b64(os.path.join(tex, 'wood_plank_wall_diff.jpg')), 'wallNormal': b64(os.path.join(tex, 'wood_plank_wall_nor.jpg')),
}
segs = cfg['timeline']['segments']
times = [float(x) for x in args.at.split(',') if x]
for item in [x for x in args.segments.split(',') if x]:
    i, _, frac = item.partition('@'); s = segs[int(i)]; times.append(s['start'] + s['dur'] * float(frac or 0.6))

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, '.js': 'text/javascript', '.cjs': 'text/javascript'}
server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=server.serve_forever, daemon=True).start()
with sync_playwright() as pw:
    browser = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
    page = browser.new_page(viewport={'width': 1920, 'height': 1080})
    logs = []
    page.on('console', lambda m: logs.append(m.type + ': ' + m.text))
    page.on('pageerror', lambda e: logs.append('PAGEERROR ' + str(e)))
    page.goto('http://127.0.0.1:%d/src/tips/render.html' % server.server_port)
    try:
        page.wait_for_function('window.__tipsRenderReady === true', timeout=30000)
        t0 = time.time(); page.evaluate('cfg => window.TipsRender.init(cfg)', cfg); print('init %.1fs, total %.1fs, %d segments' % (time.time() - t0, cfg['timeline']['total'], len(segs)))
        for n, t in enumerate(times):
            t0 = time.time(); data = page.evaluate('t => window.TipsRender.still(t)', t)
            path = os.path.join(args.out, 'f%02d.jpg' % n); open(path, 'wb').write(base64.b64decode(data))
            seg = next((s for s in segs if t < s['start'] + s['dur']), segs[-1])
            print(path, '%.2fs' % t, seg['kind'], seg.get('op', ''), 'draw %.1fs' % (time.time() - t0))
    finally:
        for line in logs[:20]: print(line[:600])
        browser.close()
