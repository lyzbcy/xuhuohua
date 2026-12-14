"""Headless UI checks. Run with Playwright and Edge. No account, app API or network."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'software'))
from backend.window_layout import fit

with sync_playwright() as pw:
    with pw.chromium.launch(channel='msedge',headless=True) as browser:
        checks=0
        for dpi in (96,120,144,168,192):
            page=browser.new_page(device_scale_factor=dpi/96,reduced_motion='reduce')
            page.route('**/*',lambda r:r.continue_() if r.request.url.startswith('file:') else r.abort())
            page.goto((root/'software/ui/index.html').as_uri())
            page.evaluate("""() => {
              document.documentElement.classList.add('windows-frame');
              for(const e of document.querySelectorAll('body *'))
                if(e instanceof HTMLElement) e.dataset.testSize=parseFloat(getComputedStyle(e).fontSize);
            }""")
            for width,height in [(1366,768),(1920,1080),(2560,1440),(3840,2160)]:
                area=(0,0,width,height-round(48*dpi/96))
                _,_,w,h,mw,mh=fit(area,dpi)
                for a,b in [(w,h),(mw,mh),area[2:]]:
                    page.set_viewport_size(dict(width=int(a*96/dpi),height=int(b*96/dpi)))
                    for font in (1,1.25):
                        errors=page.evaluate("""scale=>{
                          const errors=[], q=s=>document.querySelector(s),main=q('.main'),pages=[...document.querySelectorAll('.page')];
                          for (const e of document.querySelectorAll('[data-test-size]')) e.style.fontSize=Number(e.dataset.testSize)*scale+'px';
                          if(pages.length<11)errors.push('missing pages');
                          for(const p of pages){
                            for(const e of pages)e.classList.toggle('active',e===p);
                            if (main.scrollWidth>main.clientWidth+2)errors.push([p.id,main.scrollWidth-main.clientWidth]);
                          }
                          for(const el of document.querySelectorAll('.window-control,.nav-item')){
                            el.scrollIntoView({block:'nearest'});
                            const r=el.getBoundingClientRect(),hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
                            if(!el.contains(hit)) errors.push(el.id||el.dataset.window||el.dataset.page);
                          }
                          if(document.documentElement.scrollHeight>innerHeight+1||document.documentElement.scrollWidth>innerWidth+1)errors.push('overflow');
                          return errors;
                        }""",font)
                        assert not errors,(width,height,dpi,a,b,font,errors)
                        checks+=1
            page.close()
        print('LAYOUT PASS',checks,'viewports and font variants, 11 pages each')
