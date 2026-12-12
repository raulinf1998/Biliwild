import os,sqlite3,uuid,json
from pathlib import Path
from typing import Optional,List
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from urllib.error import URLError,HTTPError
from fastapi import FastAPI,UploadFile,File,Form,HTTPException
from fastapi.responses import FileResponse,JSONResponse
from fastapi.staticfiles import StaticFiles
DATA=Path(os.getenv("DATA_DIR","/data")); UP=DATA/"uploads"; UP.mkdir(parents=True,exist_ok=True); DB=DATA/"naturadex.sqlite3"
app=FastAPI(title="Bilizoo")
def conn():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
with conn() as c:
 c.execute("""CREATE TABLE IF NOT EXISTS species(id INTEGER PRIMARY KEY,common_name TEXT NOT NULL,scientific_name TEXT NOT NULL,english_name TEXT DEFAULT '',animal_group TEXT DEFAULT 'Aves',family TEXT DEFAULT '',rarity TEXT DEFAULT 'Por determinar',discovery_date TEXT DEFAULT '',location TEXT DEFAULT '',country TEXT DEFAULT '',region TEXT DEFAULT '',lat REAL,lon REAL,description TEXT DEFAULT '',notes TEXT DEFAULT '',illustration TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
 c.execute("CREATE TABLE IF NOT EXISTS photos(id INTEGER PRIMARY KEY,species_id INTEGER NOT NULL,filename TEXT NOT NULL)")
 c.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
 c.execute("CREATE TABLE IF NOT EXISTS goals(id INTEGER PRIMARY KEY,name TEXT NOT NULL,target INTEGER NOT NULL CHECK(target>0),created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
def item(r):
 d=dict(r)
 with conn() as c: d["photos"]=[dict(x) for x in c.execute("SELECT id,filename FROM photos WHERE species_id=?",(d["id"],))]
 return d
def gbif_get(path,params):
 url="https://api.gbif.org/v1/"+path+"?"+urlencode(params)
 req=Request(url,headers={"User-Agent":"Bilizoo/1.0 (personal biodiversity journal)","Accept":"application/json"})
 try:
  with urlopen(req,timeout=12) as res: return json.loads(res.read().decode("utf-8"))
 except (URLError,HTTPError,TimeoutError) as e: raise HTTPException(502,"No se pudo conectar con GBIF") from e
@app.get("/api/gbif/match")
def gbif_match(name:str):
 if not name.strip(): raise HTTPException(400,"Indica un nombre científico")
 d=gbif_get("species/match",{"name":name.strip(),"verbose":"false"})
 return {"matchType":d.get("matchType"),"scientificName":d.get("scientificName"),"canonicalName":d.get("canonicalName"),"rank":d.get("rank"),"confidence":d.get("confidence"),"usageKey":d.get("usageKey")}
@app.get("/api/taxonomy/search")
def taxonomy_search(q:str):
 q=q.strip()
 if len(q)<2: return []
 rows=gbif_get("species/suggest",{"q":q,"limit":15})
 return [{"key":x.get("key"),"scientific_name":x.get("scientificName") or x.get("canonicalName") or "","common_name":x.get("vernacularName") or x.get("canonicalName") or x.get("scientificName") or "","rank":x.get("rank",""),"family":x.get("family",""),"kingdom":x.get("kingdom",""),"class":x.get("class",""),"order":x.get("order","")} for x in rows]
@app.get("/api/taxonomy/{key}")
def taxonomy_detail(key:int):
 tax=gbif_get("species/"+str(key),{})
 names=gbif_get("species/"+str(key)+"/vernacularNames",{})
 name_rows=names if isinstance(names,list) else names.get("results",[])
 preferred=[x for x in name_rows if x.get("language") in ("spa","es")]
 english=[x for x in name_rows if x.get("language")=="eng"]
 common=(preferred or english or name_rows)
 return {"key":key,"scientific_name":tax.get("scientificName") or tax.get("canonicalName",""),"common_name":common[0].get("vernacularName","") if common else tax.get("canonicalName",""),"english_name":english[0].get("vernacularName","") if english else "","family":tax.get("family",""),"kingdom":tax.get("kingdom",""),"class":tax.get("class",""),"rank":tax.get("rank",""),"description":""}
@app.get("/api/gbif/occurrences")
def gbif_occurrences(scientific_name:str,country:str="ES"):
 if not scientific_name.strip(): raise HTTPException(400,"Indica un nombre científico")
 d=gbif_get("occurrence/search",{"scientificName":scientific_name.strip(),"country":country,"limit":0,"facet":"month","facetLimit":12})
 facets=d.get("facets") or []
 months=[]
 for facet in facets:
  if facet.get("field")=="MONTH":
   months=[{"month":int(x["name"]),"count":x["count"]} for x in facet.get("counts",[]) if str(x.get("name","")).isdigit()]
 return {"count":d.get("count",0),"months":[x["month"] for x in sorted(months,key=lambda x:x["month"])],"monthly_counts":months,"country":country,"source":"GBIF"}

@app.get("/api/settings")
def get_settings():
 with conn() as c: rows={r["key"]:r["value"] for r in c.execute("SELECT key,value FROM settings")}
 return {"ebird_configured":bool(rows.get("ebird_api_key")),"ebirdst_configured":bool(rows.get("ebirdst_access_key")),"ebird_region":rows.get("ebird_region","ES-AS")}
@app.put("/api/settings")
def save_settings(payload:dict):
 key=str(payload.get("ebird_api_key","")).strip()
 stkey=str(payload.get("ebirdst_access_key","")).strip()
 region=str(payload.get("ebird_region","ES-AS")).strip() or "ES-AST"
 if len(key)>200 or len(stkey)>300: raise HTTPException(400,"Clave demasiado larga")
 with conn() as c:
  if key: c.execute("INSERT INTO settings(key,value) VALUES('ebird_api_key',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,))
  elif payload.get("clear_ebird_key"): c.execute("DELETE FROM settings WHERE key='ebird_api_key'")
  if stkey: c.execute("INSERT INTO settings(key,value) VALUES('ebirdst_access_key',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(stkey,))
  elif payload.get("clear_ebirdst_key"): c.execute("DELETE FROM settings WHERE key='ebirdst_access_key'")
  c.execute("INSERT INTO settings(key,value) VALUES('ebird_region',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(region,))
 return {"ebird_configured":bool(key) or not payload.get("clear_ebird_key"),"ebirdst_configured":bool(stkey) or not payload.get("clear_ebirdst_key"),"ebird_region":region}
def ebird_request(path,params=None):
 with conn() as c: row=c.execute("SELECT value FROM settings WHERE key='ebird_api_key'").fetchone()
 if not row: raise HTTPException(400,"Añade primero tu clave eBird en Ajustes")
 url="https://api.ebird.org/v2/"+path
 if params: url+="?"+urlencode(params)
 req=Request(url,headers={"X-eBirdApiToken":row["value"],"Accept":"application/json","User-Agent":"Bilizoo/1.0"})
 try:
  with urlopen(req,timeout=15) as res: return json.loads(res.read().decode("utf-8"))
 except HTTPError as e:
  if e.code==403: raise HTTPException(403,"eBird ha rechazado la clave API")
  raise HTTPException(502,"Error de la API eBird")
 except (URLError,TimeoutError) as e: raise HTTPException(502,"No se pudo conectar con eBird") from e
@app.get("/api/ebird/recent")
def ebird_recent(region:str="ES-AS",back:int=30):
 return ebird_request("data/obs/"+region+"/recent",{"back":min(max(back,1),30),"includeProvisional":"true"})
@app.get("/api/ebird/taxonomy")
def ebird_taxonomy(q:str):
 rows=ebird_request("ref/taxonomy/ebird",{"fmt":"json","cat":"species"})
 q=q.lower().strip()
 return [x for x in rows if q in x.get("comName","").lower() or q in x.get("sciName","").lower()][:30]

@app.get("/api/ebirdst/files/{scientific_name:path}")
def ebirdst_files(scientific_name:str,version:int=2023):
 if version not in (2023,): raise HTTPException(400,"Versión de Status disponible: 2023")
 with conn() as c: row=c.execute("SELECT value FROM settings WHERE key='ebirdst_access_key'").fetchone()
 if not row: raise HTTPException(400,"Configura primero la clave de eBird Status and Trends en Ajustes")
 tax=ebird_request("ref/taxonomy/ebird",{"fmt":"json","cat":"species","locale":"es"})
 q=scientific_name.strip().casefold()
 matches=[x for x in tax if str(x.get("sciName","")).casefold()==q]
 if not matches: raise HTTPException(404,"No se encontró un código eBird para esta especie")
 code=matches[0].get("speciesCode")
 url="https://st-download.ebird.org/v1/list-obj/"+str(version)+"/"+code+"?key="+row["value"]
 req=Request(url,headers={"Accept":"application/json","User-Agent":"Bilizoo/1.0"})
 try:
  with urlopen(req,timeout=20) as res: files=json.loads(res.read().decode("utf-8"))
 except HTTPError as e: raise HTTPException(502,"eBird Status and Trends no ha aceptado la clave o la consulta") from e
 except (URLError,TimeoutError,ValueError) as e: raise HTTPException(502,"No se pudo consultar eBird Status and Trends") from e
 selected=[x for x in files if "/weekly/" in x and ("occurrence_median_3km" in x or "abundance_median_3km" in x)]
 return {"species_code":code,"version":version,"files":selected,"source":"eBird Status and Trends","resolution":"3 km","weeks":len([x for x in selected if "occurrence_median_3km" in x])}

@app.put("/api/species/{sid}")
async def update_species(sid:int,common_name:str=Form(...),scientific_name:str=Form(...),family:str=Form(""),rarity:str=Form("Por determinar"),discovery_date:str=Form(""),location:str=Form(""),region:str=Form(""),country:str=Form(""),description:str=Form(""),notes:str=Form("")):
 with conn() as c:
  cur=c.execute("UPDATE species SET common_name=?,scientific_name=?,family=?,rarity=?,discovery_date=?,location=?,region=?,country=?,description=?,notes=? WHERE id=?",(common_name,scientific_name,family,rarity,discovery_date,location,region,country,description,notes,sid))
  if cur.rowcount==0: raise HTTPException(404,"No encontrada")
 return {"ok":True}
@app.get("/api/species")
def all_species():
 with conn() as c: rows=c.execute("SELECT * FROM species ORDER BY common_name COLLATE NOCASE").fetchall()
 return [item(r) for r in rows]
@app.get("/api/goals")
def get_goals():
 with conn() as c: return [dict(x) for x in c.execute("SELECT id,name,target,created_at FROM goals ORDER BY id")]
@app.post("/api/goals")
def add_goal(payload:dict):
 name=str(payload.get("name","")).strip()
 try: target=int(payload.get("target",0))
 except (TypeError,ValueError): raise HTTPException(400,"La meta debe ser un número")
 if not name or len(name)>100: raise HTTPException(400,"El nombre debe tener entre 1 y 100 caracteres")
 if target<1 or target>10000: raise HTTPException(400,"La meta debe estar entre 1 y 10.000")
 with conn() as c: cur=c.execute("INSERT INTO goals(name,target) VALUES(?,?)",(name,target))
 return {"id":cur.lastrowid,"name":name,"target":target}
@app.delete("/api/goals/{gid}")
def delete_goal(gid:int):
 with conn() as c:
  cur=c.execute("DELETE FROM goals WHERE id=?",(gid,))
  if not cur.rowcount: raise HTTPException(404,"Objetivo no encontrado")
 return {"ok":True}
@app.get("/api/album")
def get_album():
 with conn() as c:
  rows=c.execute("SELECT p.id,p.filename,p.species_id,s.common_name,s.scientific_name FROM photos p JOIN species s ON s.id=p.species_id ORDER BY p.id DESC").fetchall()
  mains=c.execute("SELECT id,illustration,common_name,scientific_name FROM species ORDER BY id DESC").fetchall()
 return {"photos":[dict(x) for x in rows],"illustrations":[dict(x) for x in mains]}
@app.get("/api/stats")
def stats():
 with conn() as c:
  total=c.execute("SELECT COUNT(*) n FROM species").fetchone()["n"]
  groups=c.execute("SELECT animal_group name,COUNT(*) value FROM species GROUP BY animal_group").fetchall()
 return {"total":total,"groups":[dict(x) for x in groups]}
@app.post("/api/species")
async def add(common_name:str=Form(...),scientific_name:str=Form(...),english_name:str=Form(""),animal_group:str=Form("Aves"),family:str=Form(""),rarity:str=Form("Por determinar"),discovery_date:str=Form(""),location:str=Form(""),country:str=Form(""),region:str=Form(""),lat:Optional[str]=Form(None),lon:Optional[str]=Form(None),description:str=Form(""),notes:str=Form(""),illustration:UploadFile=File(...)):
 ext=Path(illustration.filename or "image.jpg").suffix.lower()
 if ext not in [".jpg",".jpeg",".png",".webp"]: raise HTTPException(400,"Formato no admitido (JPG, PNG o WebP)")
 name=uuid.uuid4().hex+ext; (UP/name).write_bytes(await illustration.read())
 with conn() as c:
  duplicate=c.execute("SELECT id,common_name FROM species WHERE lower(scientific_name)=lower(?)",(scientific_name.strip(),)).fetchone()
  if duplicate: raise HTTPException(409,"Esta especie ya está en tu colección: "+duplicate["common_name"])
  cur=c.execute("INSERT INTO species(common_name,scientific_name,english_name,animal_group,family,rarity,discovery_date,location,country,region,lat,lon,description,notes,illustration) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(common_name,scientific_name,english_name,animal_group,family,rarity,discovery_date,location,country,region,float(lat) if lat else None,float(lon) if lon else None,description,notes,name))
  sid=cur.lastrowid
 return {"id":sid}
@app.post("/api/species/{sid}/photos")
async def photos(sid:int,files:List[UploadFile]=File(...)):
 with conn() as c:
  if not c.execute("SELECT id FROM species WHERE id=?",(sid,)).fetchone(): raise HTTPException(404,"No encontrada")
  for f in files:
   ext=Path(f.filename or "photo.jpg").suffix.lower()
   if ext in [".jpg",".jpeg",".png",".webp"]:
    n=uuid.uuid4().hex+ext; (UP/n).write_bytes(await f.read()); c.execute("INSERT INTO photos(species_id,filename) VALUES(?,?)",(sid,n))
 return {"ok":True}
@app.delete("/api/species/{sid}")
def delete(sid:int):
 with conn() as c:
  r=c.execute("SELECT illustration FROM species WHERE id=?",(sid,)).fetchone()
  if not r: raise HTTPException(404,"No encontrada")
  ps=c.execute("SELECT filename FROM photos WHERE species_id=?",(sid,)).fetchall()
  c.execute("DELETE FROM photos WHERE species_id=?",(sid,)); c.execute("DELETE FROM species WHERE id=?",(sid,))
 for n in [r["illustration"]]+[p["filename"] for p in ps]: (UP/n).unlink(missing_ok=True)
 return {"ok":True}
@app.get("/api/export")
def export():
 with conn() as c: rows=[item(r) for r in c.execute("SELECT * FROM species").fetchall()]
 return JSONResponse(rows,headers={"Content-Disposition":"attachment; filename=bilizoo.json"})
@app.get("/media/{filename}")
def media(filename:str):
 p=UP/Path(filename).name
 if not p.exists(): raise HTTPException(404,"Imagen no encontrada")
 return FileResponse(p)
app.mount("/",StaticFiles(directory="app/static",html=True),name="static")
