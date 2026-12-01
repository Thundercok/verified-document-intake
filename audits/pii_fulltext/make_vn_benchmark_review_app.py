"""Build an offline, blind human annotation app for the private Vietnamese OCR benchmark."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path


FIELDS = ("document_number", "issue_date", "legal_citation", "issuer", "signer", "amount", "effective_date")


def safe_json(value) -> str:
    return (json.dumps(value, ensure_ascii=True, separators=(",", ":"))
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", type=Path, default=Path("data/private/fulltext/vn_gov_ocr_benchmark_v1/manifest_rendered.tsv"))
    ap.add_argument("--out", type=Path, default=Path("data/private/fulltext/vn_gov_ocr_benchmark_v1/review_app.html"))
    args = ap.parse_args()
    with args.manifest.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    if not rows:
        raise SystemExit("benchmark manifest is empty")

    payload_rows = []
    for row in rows:
        image = Path(row["image_path"])
        if not image.is_file():
            raise SystemExit("a benchmark page image is missing")
        if row["needs_render"] == "True":
            raise SystemExit("render all selected test images before building the review app")
        payload_rows.append({
            "doc_id": row["document_id"],
            "page": int(row["page_number"]),
            "page_id": row["page_id"],
            "split": row["split"],
            "image": Path(os.path.relpath(image, args.out.parent)).as_posix(),
            "image_sha256": row["image_sha256"],
        })

    args.out.parent.mkdir(parents=True, exist_ok=True)
    manifest_sha = hashlib.sha256(args.manifest.read_bytes()).hexdigest()
    html = PAGE.replace("__PAGES__", safe_json(payload_rows))
    html = html.replace("__MANIFEST_SHA__", manifest_sha).replace("__FIELDS__", safe_json(FIELDS))
    args.out.write_text(html, encoding="utf-8")
    print(f"wrote blind offline annotation app for {len(rows)} pages to {args.out}")


PAGE = r'''<!doctype html>
<html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Gán nhãn OCR tiếng Việt</title>
<style>
:root{font:15px/1.45 system-ui,-apple-system,sans-serif;color:#18232d;background:#f2f5f7}*{box-sizing:border-box}
body{margin:0}.top{position:sticky;top:0;background:#fff;border-bottom:1px solid #d5dde4;padding:10px 14px;z-index:3;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
.top strong{font-size:17px}.top label{display:flex;gap:6px;align-items:center}.top input{padding:6px;border:1px solid #b6c0ca;border-radius:5px}.top button,button{padding:7px 10px;border:1px solid #aeb9c4;border-radius:6px;background:#fff;font:inherit;cursor:pointer}.top button:disabled,button:disabled{opacity:.45;cursor:not-allowed}
#progress{font-variant-numeric:tabular-nums;color:#536170}.actions{display:flex;gap:7px;margin-left:auto}button.primary{color:white;background:#125ca1;border-color:#125ca1}
main{max-width:1700px;margin:12px auto;padding:0 12px;display:grid;grid-template-columns:minmax(400px,1.2fr) minmax(430px,.8fr);gap:12px}
section{background:#fff;border:1px solid #d8e0e6;border-radius:8px;padding:12px;min-width:0}.head{display:flex;justify-content:space-between;gap:10px;align-items:center}.head h1{font-size:16px;margin:0}.hint{font-size:12px;color:#52606d}.imgscroll{height:calc(100vh - 145px);min-height:490px;overflow:auto;background:#e8edf1;display:grid;place-items:start center;margin-top:8px}.canvaswrap{position:relative;width:max-content;max-width:100%;line-height:0}.canvaswrap img{display:block;max-width:min(100%,900px);height:auto}.canvaswrap canvas{position:absolute;inset:0;width:100%;height:100%;touch-action:none}
label.block{display:block;font-weight:650;margin:8px 0 4px}textarea{width:100%;border:1px solid #b5c0ca;border-radius:6px;padding:8px;font:14px/1.5 ui-monospace,SFMono-Regular,monospace;resize:vertical}#pageText{height:220px}.fieldgrid{display:grid;grid-template-columns:1fr 1fr;gap:7px}.field{border:1px solid #d8e0e6;border-radius:6px;padding:7px}.field label{font-size:13px;font-weight:650}.field select,.field input{width:100%;margin-top:4px;padding:6px;border:1px solid #bac4cd;border-radius:4px}.lines{max-height:230px;overflow:auto;border:1px solid #d8e0e6;border-radius:6px;padding:6px}.line{display:grid;grid-template-columns:50px 1fr auto;gap:6px;align-items:start;margin:4px 0}.line textarea{height:54px}.line select{width:115px;padding:5px}.note{background:#fff6df;border:1px solid #edd28e;border-radius:6px;padding:8px;font-size:13px;margin:8px 0}.red{color:#9d2c1c}.spacer{flex:1}
@media(max-width:950px){main{grid-template-columns:1fr}.imgscroll{height:55vh;min-height:320px}.actions{margin-left:0}}
</style>
<body>
<header class="top"><strong>Chép chuẩn độc lập</strong><span id="progress"></span>
<label>Người gán nhãn <input id="reviewer" autocomplete="off" placeholder="Mã người duyệt"></label>
<label>Ngày <input id="date" type="date"></label>
<div class="actions"><button id="prev">← Trước</button><button id="next">Sau →</button><button id="backup">Sao lưu tiến độ</button><button id="export" class="primary">Xuất gold JSONL</button></div></header>
<main><section><div class="head"><h1 id="pageLabel"></h1><label class="hint"><input id="boxMode" type="checkbox"> Vẽ hộp dòng chữ</label></div>
<div class="imgscroll"><div id="canvaswrap" class="canvaswrap"><img id="image" alt="Ảnh trang tài liệu"><canvas id="overlay"></canvas></div></div>
<p class="hint">Trang được hiển thị độc lập, không có kết quả OCR. Bật “Vẽ hộp dòng chữ” rồi kéo trên ảnh để gán vùng chữ. Tọa độ xuất ra theo pixel ảnh gốc.</p></section>
<section><div class="note">Chép trực tiếp từ ảnh. Giữ nguyên dấu, chữ hoa, dấu câu, số và thứ tự dòng. Không suy đoán chữ mờ; nếu không đọc được, ghi chú và đánh dấu dòng tương ứng.</div>
<label class="block" for="pageText">Bản chép toàn trang</label><textarea id="pageText" spellcheck="false"></textarea>
<div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px"><label><input id="blank" type="checkbox"> Xác nhận trang trắng/không có chữ</label><button id="addLine">Thêm dòng (vẽ trên ảnh khi bật chế độ)</button></div>
<label class="block">Dòng chữ và hộp vị trí <span class="hint">(track phát hiện + nhận dạng; có thể bổ sung sau)</span></label><div id="lineList" class="lines"></div>
<div style="display:flex;justify-content:space-between;align-items:center;margin-top:10px"><label><input id="fieldsDone" type="checkbox"> Đã kiểm tra đủ các trường quan trọng dưới đây</label></div>
<div id="fields" class="fieldgrid"></div>
<p class="hint">Trường cần đánh dấu “Vắng mặt” hoặc “Có” sau khi xem ảnh: số văn bản, ngày ban hành, viện dẫn pháp lý, cơ quan, người ký, số tiền, ngày hiệu lực. Có thể để trống phần này nếu chỉ làm track chép toàn văn.</p>
<button id="save" class="primary" style="margin-top:8px">Lưu trang đã đối chiếu</button> <button id="unmark">Bỏ trạng thái đã duyệt</button>
<p class="hint">Tiến độ được lưu cục bộ trong trình duyệt. Chỉ xuất bản gold khi đã duyệt mọi trang; bản sao lưu riêng dùng để tiếp tục sau.</p></section></main>
<script>
const pages=__PAGES__,fieldNames=__FIELDS__,storeKey="vn-gov-ocr-review-__MANIFEST_SHA__";
let state=pages.map(p=>({...p,reviewed:false,text:"",blank:false,fieldsDone:false,fields:{},lines:[]})),idx=0,drag=null;
const $=id=>document.getElementById(id),image=$("image"),canvas=$("overlay"),ctx=canvas.getContext("2d");
const names={document_number:"Số văn bản",issue_date:"Ngày ban hành",legal_citation:"Viện dẫn pháp lý",issuer:"Cơ quan ban hành",signer:"Người ký",amount:"Số tiền / giá trị",effective_date:"Ngày hiệu lực"};
try{const x=JSON.parse(localStorage.getItem(storeKey)||"null");if(x&&x.length===pages.length&&x.every((r,i)=>r.page_id===pages[i].page_id))state=x;}catch(_e){}
const first=state.find(x=>x.reviewer);if(first){$("reviewer").value=first.reviewer;$("date").value=first.reviewed_at||"";}
function persist(){try{localStorage.setItem(storeKey,JSON.stringify(state));}catch(_e){alert("Không lưu được localStorage; hãy tải bản sao lưu.");}}
function syncFields(){const box=$("fields");box.replaceChildren();for(const key of fieldNames){const d=state[idx].fields[key]||{status:"unchecked",value:""};const div=document.createElement("div");div.className="field";const label=document.createElement("label");label.textContent=names[key];const sel=document.createElement("select");for(const [v,t] of [["unchecked","Chưa kiểm tra"],["present","Có trên trang"],["absent","Vắng mặt"]]){const o=document.createElement("option");o.value=v;o.textContent=t;sel.append(o);}sel.value=d.status;const input=document.createElement("input");input.placeholder="Giá trị chính xác";input.value=d.value||"";input.disabled=d.status!=="present";sel.onchange=()=>{state[idx].fields[key]={status:sel.value,value:sel.value==="present"?input.value:""};input.disabled=sel.value!=="present";persist();};input.oninput=()=>{state[idx].fields[key]={status:sel.value,value:input.value};persist();};div.append(label,sel,input);box.append(div);}}
function draw(){if(!image.naturalWidth)return;canvas.width=image.naturalWidth;canvas.height=image.naturalHeight;ctx.clearRect(0,0,canvas.width,canvas.height);state[idx].lines.forEach((l,i)=>{const p=l.polygon;if(!p||p.length<4)return;ctx.beginPath();ctx.moveTo(p[0][0],p[0][1]);for(let j=1;j<p.length;j++)ctx.lineTo(p[j][0],p[j][1]);ctx.closePath();ctx.lineWidth=Math.max(2,canvas.width/900);ctx.strokeStyle=i===state[idx].activeLine?"#ff3b30":"#1268b3";ctx.fillStyle="rgba(18,104,179,.12)";ctx.fill();ctx.stroke();ctx.fillStyle="#ff3b30";ctx.font=`${Math.max(20,canvas.width/70)}px sans-serif`;ctx.fillText(String(i+1),p[0][0]+4,p[0][1]+Math.max(20,canvas.width/70));});if(drag){ctx.strokeStyle="#e33726";ctx.lineWidth=4;ctx.strokeRect(drag.x,drag.y,drag.cx-drag.x,drag.cy-drag.y);}}
function lineUI(){const box=$("lineList");box.replaceChildren();state[idx].lines.forEach((l,i)=>{const row=document.createElement("div");row.className="line";const tag=document.createElement("button");tag.textContent=`${i+1}`;tag.onclick=()=>{state[idx].activeLine=i;draw();};const text=document.createElement("textarea");text.placeholder="Chép đúng dòng này";text.value=l.text||"";text.oninput=()=>{l.text=text.value;persist();};const right=document.createElement("div");const leg=document.createElement("select");for(const v of ["legible","partially_legible","unreadable","ignore"]){const o=document.createElement("option");o.value=v;o.textContent=v;leg.append(o);}leg.value=l.legibility||"legible";leg.onchange=()=>{l.legibility=leg.value;persist();};const del=document.createElement("button");del.textContent="×";del.title="Xóa hộp";del.onclick=()=>{state[idx].lines.splice(i,1);draw();lineUI();persist();};right.append(leg,del);row.append(tag,text,right);box.append(row);});}
function render(){const p=state[idx];$("pageLabel").textContent=`${idx+1}/${state.length} · ${p.page_id} · ${p.split}`;image.onload=()=>{canvas.width=image.naturalWidth;canvas.height=image.naturalHeight;draw();};image.src=p.image;$("pageText").value=p.text||"";$("blank").checked=Boolean(p.blank);$("fieldsDone").checked=Boolean(p.fieldsDone);$("boxMode").checked=false;drag=null;lineUI();syncFields();$("prev").disabled=idx===0;$("next").disabled=idx===state.length-1;const n=state.filter(x=>x.reviewed).length;$("progress").textContent=`${n}/${state.length} trang đã duyệt`;$("export").disabled=n!==state.length;draw();}
function point(e){const r=canvas.getBoundingClientRect();return {x:(e.clientX-r.left)*canvas.width/r.width,y:(e.clientY-r.top)*canvas.height/r.height};}
canvas.onpointerdown=e=>{if(!$("boxMode").checked)return;canvas.setPointerCapture(e.pointerId);const p=point(e);drag={x:p.x,y:p.y,cx:p.x,cy:p.y};draw();};
canvas.onpointermove=e=>{if(!drag)return;const p=point(e);drag.cx=p.x;drag.cy=p.y;draw();};
canvas.onpointerup=e=>{if(!drag)return;const d=drag;drag=null;const x1=Math.max(0,Math.min(d.x,d.cx)),x2=Math.min(canvas.width,Math.max(d.x,d.cx)),y1=Math.max(0,Math.min(d.y,d.cy)),y2=Math.min(canvas.height,Math.max(d.y,d.cy));if(x2-x1>4&&y2-y1>4){const lines=state[idx].lines;lines.push({line_id:`l${lines.length+1}`,reading_order:lines.length,polygon:[[x1,y1],[x2,y1],[x2,y2],[x1,y2]],text:"",legibility:"legible"});state[idx].activeLine=lines.length-1;lineUI();persist();}draw();};
$("pageText").oninput=()=>{state[idx].text=$("pageText").value;persist();};$("blank").onchange=()=>{state[idx].blank=$("blank").checked;persist();};$("fieldsDone").onchange=()=>{state[idx].fieldsDone=$("fieldsDone").checked;persist();};
$("reviewer").oninput=()=>persist();$("date").onchange=()=>persist();$("prev").onclick=()=>{idx--;render();};$("next").onclick=()=>{idx++;render();};
$("save").onclick=()=>{const p=state[idx],who=$("reviewer").value.trim(),date=$("date").value;if(!who||!date){alert("Nhập mã người duyệt và ngày trước.");return;}if(!p.text.trim()&&!p.blank){alert("Nhập bản chép hoặc xác nhận trang trắng.");return;}if(p.blank&&p.text.trim()){alert("Trang được đánh dấu trắng nhưng vẫn có bản chép.");return;}if(p.fieldsDone&&fieldNames.some(k=>!p.fields[k]||p.fields[k].status==="unchecked")){alert("Hãy chọn Có/Vắng mặt cho từng trường, hoặc bỏ chọn phần kiểm tra trường.");return;}if(p.lines.some(l=>!l.text.trim()&&l.legibility==="legible")){alert("Mỗi dòng đọc được cần có bản chép.");return;}p.reviewed=true;p.reviewer=who;p.reviewer_type="human";p.reviewed_at=date;persist();render();};
$("unmark").onclick=()=>{state[idx].reviewed=false;persist();render();};$("addLine").onclick=()=>{if(!$("boxMode").checked){alert("Bật chế độ vẽ hộp dòng chữ trước.");return;}alert("Kéo trên ảnh để tạo hộp cho từng dòng.");};
function makeRecord(p){const critical=fieldNames.map(k=>{const v=p.fields[k]||{status:"unchecked",value:""};return {field_name:k,present:v.status==="present",values:v.status==="present"&&v.value.trim()?[{text:v.value.trim(),evidence_line_ids:[]}]:[]};});const fields={};for(const k of fieldNames)fields[k]=p.fieldsDone&&p.fields[k]?.status==="present"?p.fields[k].value.trim():"";return {doc_id:p.doc_id,page:p.page,text:p.text,reviewer_type:"human",reviewer:p.reviewer,reviewed_at:p.reviewed_at,source:"human_corrected",split:p.split,page_id:p.page_id,image_sha256:p.image_sha256,fields_reviewed:Boolean(p.fieldsDone),fields:p.fieldsDone?fields:null,blank_page:Boolean(p.blank),critical_fields:p.fieldsDone?critical:[],lines:p.lines.map((l,i)=>({...l,reading_order:i}))};}
function download(name,content,type){const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([content],{type}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);}
$("backup").onclick=()=>download("vn-gov-ocr-review-progress.json",JSON.stringify({manifest_sha256:"__MANIFEST_SHA__",state},null,2),"application/json");
$("export").onclick=()=>{if(state.some(p=>!p.reviewed)){alert("Cần duyệt toàn bộ trang trước khi xuất gold.");return;}const lines=state.map(p=>JSON.stringify(makeRecord(p))).join("\n")+"\n";download("vn-gov-ocr-human-gold.jsonl",lines,"application/x-ndjson");};
document.addEventListener("keydown",e=>{if(e.altKey&&e.key==="ArrowLeft")$("prev").click();if(e.altKey&&e.key==="ArrowRight")$("next").click();});render();
</script></body></html>'''


if __name__ == "__main__":
    main()
