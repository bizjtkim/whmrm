from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from pptx import Presentation
from pptx.util import Pt
from pptx.enum.text import PP_ALIGN
from tempfile import TemporaryDirectory
import json, subprocess

ROOT=Path(__file__).resolve().parent
TEMPLATE=ROOT/'upload'/'B2B견적서_20260929.pptx'
PRICES={'basic':('도기 / 거울 / 세면대',33000,5000),'shower':('샤워부스',48000,7300)}

def set_cell(cell,text,bold=False):
    cell.text=str(text)
    for p in cell.text_frame.paragraphs:
        for r in p.runs:
            r.font.name='맑은 고딕'; r.font.size=Pt(9); r.font.bold=bold
        p.alignment=PP_ALIGN.CENTER

def build_quote(d,out):
    prs=Presentation(str(TEMPLATE)); groups={'once':{},'membership':{}}
    for it in d['items']:
        name,once,monthly=PRICES[it['product']]; typ=it['type']; groups[typ][name]=groups[typ].get(name,0)+it['count']
    keep=[]
    for idx,typ in enumerate(('once','membership')):
        if groups[typ]: keep.append((idx,typ))
    for idx,typ in enumerate(('once','membership')):
        if typ not in [x[1] for x in keep]: prs.slides[idx]._element.getparent().remove(prs.slides[idx]._element)
    for slide_idx,typ in keep:
        slide=prs.slides[slide_idx]
        textshape=next(x for x in slide.shapes if getattr(x,'has_text_frame',False) and '수신 :' in x.text)
        year,month,day=d['date'].split('-')
        textshape.text=f"아래와 같이 견적서를 제출합니다.\n수신 : {d['company']} 귀하\n날짜 :       {year}년   {int(month)}월   {int(day)}일\n견적  유효  기간  :  제출일로부터  1개월  이내"
        for p in textshape.text_frame.paragraphs:
            for r in p.runs:r.font.name='맑은 고딕';r.font.size=Pt(10)
        tables=[x.table for x in slide.shapes if getattr(x,'has_table',False)]
        contact=tables[1];set_cell(contact.cell(0,1),d['manager']);set_cell(contact.cell(0,3),d['phone'])
        table=tables[2];tot=0; row=1
        for name,count in groups[typ].items():
            if row>=5: break
            amount=(PRICES['shower' if name=='샤워부스' else 'basic'][1] if typ=='once' else PRICES['shower' if name=='샤워부스' else 'basic'][2])*count*(1 if typ=='once' else 12)
            rate=f"{PRICES['shower' if name=='샤워부스' else 'basic'][1 if typ=='once' else 2]:,}원" if typ=='once' else f"{PRICES['shower' if name=='샤워부스' else 'basic'][2]:,}원/월"
            set_cell(table.cell(row,0),name);set_cell(table.cell(row,1),rate);set_cell(table.cell(row,2),'일시불' if typ=='once' else '1년 멤버십');set_cell(table.cell(row,3),count);set_cell(table.cell(row,4),f'{amount:,}원');tot+=amount;row+=1
        for rr in range(row,5):
            for c in range(5):set_cell(table.cell(rr,c),'')
        for c in range(1,5):set_cell(table.cell(5,c),f'{tot:,}원' if c==4 else '')
    prs.save(out)

def handle_quote(data):
    with TemporaryDirectory() as td:
        src=Path(td)/'quote.pptx';pdf=Path(td)/'quote.pdf';build_quote(data,src)
        subprocess.run(['soffice','--headless','--convert-to','pdf','--outdir',td,str(src)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return pdf.read_bytes()

class Handler(SimpleHTTPRequestHandler):
    def do_POST(self):
        if self.path!='/generate-quote-pdf':self.send_error(404);return
        try:
            n=int(self.headers.get('Content-Length','0'));data=json.loads(self.rfile.read(n));content=handle_quote(data)
            self.send_response(200);self.send_header('Content-Type','application/pdf');self.send_header('Content-Disposition',"attachment; filename*=UTF-8''quote.pdf");self.send_header('Content-Length',str(len(content)));self.end_headers();self.wfile.write(content)
        except Exception as e:
            self.send_error(500,str(e))
    def translate_path(self,path):
        from urllib.parse import unquote,urlparse
        clean=unquote(urlparse(path).path).lstrip('/') or 'wells_spacecare_calculator.html'
        target=(ROOT/clean).resolve()
        return str(target if ROOT in target.parents or target==ROOT else ROOT/'404')

if __name__=='__main__':
    print('Open http://localhost:8000/wells_spacecare_calculator.html')
    ThreadingHTTPServer(('0.0.0.0',8000),Handler).serve_forever()
