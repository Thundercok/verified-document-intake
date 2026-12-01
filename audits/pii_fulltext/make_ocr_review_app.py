"""Build an offline, single-file review app for a private OCR candidate queue."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path


def read_queue(path: Path) -> list[dict]:
    if path.suffix.lower() == ".tsv":
        with path.open(encoding="utf-8", newline="") as source:
            rows = list(csv.DictReader(source, delimiter="\t"))
    else:
        rows = [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]
    seen = set()
    for row in rows:
        key = (str(row["doc_id"]), int(row["page"]))
        if key in seen:
            raise SystemExit(f"duplicate page in queue: {key[0]}:{key[1]}")
        seen.add(key)
        if row.get("sample_index") is None:
            raise SystemExit("queue has no sample_index; regenerate it with make_ocr_review_queue.py")
    if not rows:
        raise SystemExit("review queue is empty")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--queue", type=Path, required=True, help="Private queue JSONL/TSV with sample_index")
    ap.add_argument("--image-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True, help="Write under data/private/")
    args = ap.parse_args()
    rows = read_queue(args.queue)
    for row in rows:
        image = args.image_dir / f"{int(row['sample_index']):03d}.png"
        if not image.is_file():
            raise SystemExit(f"image missing for sample {row['sample_index']}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    image_rel = Path(os.path.relpath(args.image_dir, args.out.parent)).as_posix()
    queue_digest = hashlib.sha256(args.queue.read_bytes()).hexdigest()[:20]
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    # OCR strings are untrusted input: prevent breaking out of the inline script element.
    payload = payload.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    payload = payload.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    image_rel_json = json.dumps(image_rel, ensure_ascii=True)
    image_rel_json = image_rel_json.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    document = (
        PAGE.replace("__ROWS__", payload)
        .replace("__IMAGE_DIR_JSON__", image_rel_json)
        .replace("__QUEUE_HASH__", queue_digest)
    )
    args.out.write_text(document, encoding="utf-8")
    print(f"wrote offline reviewer for {len(rows)} pages to {args.out}")


PAGE = r'''<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>OCR page review</title>
<style>
:root{font:16px/1.45 system-ui,-apple-system,sans-serif;color:#16202b;background:#f4f6f8}*{box-sizing:border-box}
body{margin:0}.bar{position:sticky;top:0;z-index:2;background:#fff;border-bottom:1px solid #d9e0e7;padding:12px 18px;display:flex;gap:14px;align-items:center;flex-wrap:wrap}
.bar strong{font-size:18px}.bar label{display:flex;gap:6px;align-items:center}.bar input{padding:6px;border:1px solid #aeb9c4;border-radius:5px}
#progress{font-variant-numeric:tabular-nums;color:#465465}.buttons{display:flex;gap:8px;margin-left:auto}.buttons button,button{border:1px solid #9eabb7;background:#fff;border-radius:6px;padding:8px 12px;cursor:pointer;font:inherit}
button.primary{background:#125ca1;color:white;border-color:#125ca1}button.correct{background:#176b45;color:white;border-color:#176b45}button:disabled{opacity:.45;cursor:not-allowed}
main{max-width:1500px;margin:16px auto;padding:0 16px;display:grid;grid-template-columns:minmax(340px,1.1fr) minmax(440px,1fr);gap:16px}
section{background:#fff;border:1px solid #d9e0e7;border-radius:9px;padding:14px;min-width:0}.pagehead{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}.pagehead h1{font-size:18px;margin:0}.badge{font-size:13px;color:#465465}
.imagewrap{height:calc(100vh - 170px);min-height:500px;background:#e9edf1;display:grid;place-items:center;overflow:auto}.imagewrap img{display:block;max-width:100%;max-height:100%;object-fit:contain;cursor:zoom-in}.imagewrap.zoomed{display:block}.imagewrap.zoomed img{max-width:none;max-height:none;object-fit:initial;cursor:zoom-out}.imagehint{font-size:12px;color:#5c6875;margin-top:8px}
.candidates{display:grid;gap:10px}.candidate{border:1px solid #d5dde4;border-radius:7px;padding:10px}.candidatehead{display:flex;gap:8px;align-items:center;font-weight:650;margin-bottom:6px}.candidate pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:210px;overflow:auto;margin:0;font:14px/1.5 ui-monospace,SFMono-Regular,monospace;background:#fafbfc;padding:8px;border-radius:4px;user-select:text}.candidate.missing{opacity:.58}
.correctbox{margin-top:12px}.correctbox label{font-weight:650;display:block;margin-bottom:5px}.correctbox textarea{width:100%;min-height:140px;resize:vertical;border:1px solid #aeb9c4;border-radius:6px;padding:9px;font:14px/1.5 ui-monospace,SFMono-Regular,monospace}
.fields{margin-top:12px;border:1px solid #d5dde4;border-radius:7px;padding:10px}.fields label{display:block;margin:6px 0}.fields input[type=text]{width:100%;padding:7px;border:1px solid #aeb9c4;border-radius:5px}
.reviewbuttons{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}.warning{font-size:13px;background:#fff8e6;border:1px solid #f0d28b;border-radius:6px;padding:9px;margin-bottom:12px}.small{font-size:12px;color:#596675}
@media(max-width:900px){main{grid-template-columns:1fr}.imagewrap{height:60vh;min-height:340px}.buttons{margin-left:0}}
</style>
<body>
<header class="bar">
  <strong>Đối chiếu bản OCR với ảnh gốc</strong>
  <span id="progress"></span>
  <label>Người duyệt <input id="reviewer" autocomplete="off" placeholder="Tên người duyệt"></label>
  <label>Ngày <input id="reviewdate" type="date"></label>
  <div class="buttons"><button id="prev">← Trang trước</button><button id="next">Trang sau →</button><button id="export" class="primary">Tải bản đã duyệt JSONL</button></div>
</header>
<main>
  <section>
    <div class="pagehead"><h1 id="pageid"></h1><span id="priority" class="badge"></span></div>
    <div class="imagewrap"><img id="pageimage" alt="Ảnh trang tài liệu"></div>
    <div class="imagehint">Bấm vào ảnh để phóng to/thu nhỏ. Đối chiếu dấu, số, dấu câu, chữ viết tay và phần bị che; xem toàn trang trước khi chọn bản.</div>
  </section>
  <section>
    <div class="warning">Người duyệt phải so từng ký tự với ảnh. Đồng thuận giữa các OCR không chứng minh là đúng. Nếu còn nghi ngờ, để trạng thái chờ và quay lại sau.</div>
    <div id="candidates" class="candidates"></div>
    <div class="correctbox"><label for="corrected">Bản chép đã sửa (chỉ dùng khi chọn “Đã sửa”)</label><textarea id="corrected" spellcheck="false"></textarea></div>
    <div class="fields"><label><input id="fieldsReviewed" type="checkbox"> Đã đối chiếu các trường dưới đây với ảnh (để trống nếu không có)</label>
      <label>Số văn bản <input id="fieldDocumentNumber" type="text" autocomplete="off"></label>
      <label>Ngày ban hành <input id="fieldIssueDate" type="text" autocomplete="off"></label>
      <label>Cơ quan ban hành <input id="fieldIssuer" type="text" autocomplete="off"></label>
      <label>Người ký <input id="fieldSigner" type="text" autocomplete="off"></label>
      <label>Số tiền / giá trị <input id="fieldAmount" type="text" autocomplete="off"></label>
      <div class="small">Tuỳ chọn, dùng để đo chính xác từng trường. Chỉ tích sau khi đã kiểm tra các trường trên ảnh; nếu không có giá trị thì để trống.</div>
    </div>
    <div class="reviewbuttons"><button id="approve" class="primary">Đã xem ảnh — duyệt ứng viên chọn</button><button id="savecorrect" class="correct">Đã xem ảnh — lưu bản đã sửa</button><button id="reset">Đặt lại trang này</button></div>
    <p class="small">Các thao tác được lưu trong localStorage nếu trình duyệt cho phép. Tệp này không kết nối mạng. Luôn tải JSONL đã duyệt và đặt vào <code>data/private/</code> trước khi chạy bước hoàn tất.</p>
  </section>
</main>
<script>
const original=__ROWS__.sort((a,b)=>Number(Boolean(b.needs_review))-Number(Boolean(a.needs_review)));
const imageDir=__IMAGE_DIR_JSON__;
const storeKey="verified-intake-ocr-review-__QUEUE_HASH__";
let rows=JSON.parse(JSON.stringify(original));
let index=0;
const $=id=>document.getElementById(id);
try{const saved=JSON.parse(localStorage.getItem(storeKey)||"null");if(saved&&saved.length===rows.length&&saved.every((r,i)=>r.doc_id===rows[i].doc_id&&r.page===rows[i].page)){rows=saved;}}catch(_e){}
const firstReviewed=rows.find(r=>r.reviewer&&r.reviewed_at);if(firstReviewed){$("reviewer").value=firstReviewed.reviewer;$("reviewdate").value=firstReviewed.reviewed_at;}
function persist(){try{localStorage.setItem(storeKey,JSON.stringify(rows));}catch(_e){}}
function candidateList(r){const list=[
  ["primary",r.primary_engine||"primary",r.primary_text],
  ["tesseract","Tesseract · "+(r.verification_source||"verification"),r.verification_text],
  ["indra","Indra OCR v1",r.indra_text],
  ["paddle","PP-OCRv6 · experimental",r.paddle_text]
];return list.filter(x=>x[2]!==null&&x[2]!==undefined);}
function render(){const r=rows[index],list=candidateList(r);$("pageid").textContent=`${index+1}/${rows.length} · ${r.doc_id} · trang ${r.page}`;$("priority").textContent=(r.needs_review?"Ưu tiên đối chiếu":"")+` · trạng thái: ${r.status||"pending"}`;
  $("pageimage").parentElement.classList.remove("zoomed");$("pageimage").src=`${imageDir}/${String(r.sample_index).padStart(3,"0")}.png`;
  const box=$("candidates");box.replaceChildren();for(const [engine,label,text] of list){const card=document.createElement("div");card.className="candidate";const head=document.createElement("label");head.className="candidatehead";const radio=document.createElement("input");radio.type="radio";radio.name="engine";radio.value=engine;radio.checked=r.selected_engine===engine||(!r.selected_engine&&engine==="primary");head.append(radio,document.createTextNode(label));const pre=document.createElement("pre");pre.textContent=text||"";card.append(head,pre);box.append(card);}
  $("corrected").value=r.corrected_text||"";$("prev").disabled=index===0;$("next").disabled=index===rows.length-1;
  const fields=r.fields||{};$("fieldsReviewed").checked=Boolean(r.fields_reviewed);
  $("fieldDocumentNumber").value=fields.document_number||"";$("fieldIssueDate").value=fields.issue_date||"";
  $("fieldIssuer").value=fields.issuer||"";$("fieldSigner").value=fields.signer||"";$("fieldAmount").value=fields.amount||"";
  const done=rows.filter(x=>x.status==="approved"||x.status==="corrected").length;$("progress").textContent=`${done}/${rows.length} đã duyệt · ${rows.length-done} còn chờ`;
}
function reviewerFields(r){const who=$("reviewer").value.trim(),day=$("reviewdate").value;if(!who||!day){alert("Nhập tên người duyệt và ngày duyệt trước.");return false;}r.reviewer_type="human";r.reviewer=who;r.reviewed_at=day;return true;}
function saveFields(r){r.fields_reviewed=$("fieldsReviewed").checked;r.fields=r.fields_reviewed?{
  document_number:$("fieldDocumentNumber").value.trim(),issue_date:$("fieldIssueDate").value.trim(),
  issuer:$("fieldIssuer").value.trim(),signer:$("fieldSigner").value.trim(),amount:$("fieldAmount").value.trim()
}:null;}
$("approve").onclick=()=>{const r=rows[index],selected=document.querySelector('input[name="engine"]:checked');if(!selected){alert("Trang này không có ứng viên OCR để duyệt.");return;}const found=candidateList(r).find(x=>x[0]===selected.value);if(!found||!String(found[2]||"").trim()){alert("Ứng viên được chọn đang trống.");return;}if(!reviewerFields(r))return;saveFields(r);r.status="approved";r.selected_engine=selected.value;r.corrected_text=null;persist();render();};
$("savecorrect").onclick=()=>{const r=rows[index],text=$("corrected").value;if(!text.trim()){alert("Nhập bản chép đã đối chiếu với ảnh.");return;}if(!reviewerFields(r))return;saveFields(r);r.status="corrected";r.selected_engine=null;r.corrected_text=text;persist();render();};
$("reset").onclick=()=>{if(!confirm("Đặt lại quyết định và bản sửa của trang này?"))return;rows[index]=JSON.parse(JSON.stringify(original[index]));persist();render();};
$("prev").onclick=()=>{index=Math.max(0,index-1);render();};$("next").onclick=()=>{index=Math.min(rows.length-1,index+1);render();};
$("pageimage").onclick=()=>$("pageimage").parentElement.classList.toggle("zoomed");
$("reviewer").onchange=()=>persist();$("reviewdate").onchange=()=>persist();
$("export").onclick=()=>{persist();const body=rows.map(r=>JSON.stringify(r)).join("\n")+"\n";const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([body],{type:"application/x-ndjson;charset=utf-8"}));a.download="ocr_pilot_reviewed.jsonl";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);};
document.addEventListener("keydown",e=>{if(e.altKey&&e.key==="ArrowLeft")$("prev").click();if(e.altKey&&e.key==="ArrowRight")$("next").click();});
render();
</script>
</body>
</html>'''


if __name__ == "__main__":
    main()
