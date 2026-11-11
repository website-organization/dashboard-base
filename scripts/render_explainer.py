import json
import subprocess
import sys
from html import escape
from pathlib import Path

from encode_explainer import encode_explainer
from explainer_scenes import scenes, styles

directory = Path(".local/agent-manual").resolve()
stage = directory / "goal-explainer-stage.html"
movie = directory / "goal-explainer-source.webm"


def browser(*arguments):
    command = ["just", "browser", "--raw", "-s=goal-explainer", *arguments]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError("Browser-Rendering fehlgeschlagen: " + result.stdout[-1500:] + result.stderr[-500:])
    return result.stdout


def prepare():
    sections = []
    for index, (title, description, action, detail) in enumerate(scenes):
        sections.append(
            "".join(
                [
                    f'<section class="scene" style="--delay:{index * 8}s"><p class="step">{index + 1:02d} / 06</p>',
                    f'<h1>{escape(title)}</h1><p class="description">{escape(description)}</p>',
                    f'<div class="action">{escape(action)}</div><p class="detail">{escape(detail)}</p></section>',
                ]
            )
        )
    stage.write_text(
        "".join(
            [
                '<!doctype html><html lang="de"><meta charset="UTF-8"><title>Website-Anleitung</title>',
                "<style>",
                styles,
                '</style><body><div class="brand"><span class="mark">b.</span>bievjucs websites</div>',
                *sections,
                "</body></html>",
            ]
        )
    )
    browser("open", "about:blank")
    browser("resize", "1280", "720")
    code = """async page=>{
      await page.setContent(__SCENE_HTML__);
      if(await page.locator('.scene').count()!==6||!await page.locator('body').textContent().then(x=>x.includes('MP4-/WebM')))
        throw Error('EXPLAINER_CONTENT');
      for(let index=0;index<6;index++){
        await page.evaluate(time=>document.getAnimations().forEach(animation=>{
          animation.pause();animation.currentTime=time;
        }),index*8000+1500);
        await page.screenshot({path:'.local/agent-manual/goal-explainer-scene-'+(index+1)+'.png'});
      }
      return {status:'PREPARED',scenes:6};
    }"""
    print(browser("run-code", code.replace("__SCENE_HTML__", json.dumps(stage.read_text()))).strip())


def record():
    assert stage.is_file()
    code = """async page=>{
      await page.setContent(__SCENE_HTML__);
      await page.evaluate(()=>document.getAnimations().forEach(animation=>{animation.pause();animation.currentTime=0;}));
      await page.screencast.start({path:PATH,size:{width:1280,height:720},fps:24});
      await page.evaluate(()=>document.getAnimations().forEach(animation=>animation.play()));
      await page.waitForTimeout(48000);
      await page.screencast.stop();
      return {recorded:true};
    }""".replace("PATH", json.dumps(str(movie))).replace("__SCENE_HTML__", json.dumps(stage.read_text()))
    print(browser("run-code", code).strip())
    encode_explainer(movie)


if sys.argv[1] == "prepare":
    prepare()
elif sys.argv[1] == "record":
    record()
else:
    raise SystemExit("Aktion muss prepare oder record sein")
