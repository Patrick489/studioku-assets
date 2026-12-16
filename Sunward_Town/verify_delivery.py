"""Read-only delivered data SHA/size validation; Python standard library only."""
from pathlib import Path
import argparse,json,hashlib,sys
p=argparse.ArgumentParser();p.add_argument('--scope',choices=['all','authoring','runtime','default_glb','exchange'],default='all');a=p.parse_args();root=Path(__file__).resolve().parent
cats={'authoring':{'Editable_Authoring','Shared_Textures'},'runtime':{'Runtime_Libraries','Shared_Textures'},'default_glb':{'Default_GLB','Shared_Textures'},'exchange':{'Default_GLB','Shared_Textures','Optional_LOD_GLB','Collision_GLB'}}
rows=json.load(open(root/'DATA_FILES.json'))['files'];rows=[r for r in rows if a.scope=='all' or r['category'] in cats[a.scope]];errors=[]
for r in rows:
 f=root/r['path']
 if not f.is_file():errors.append({'missing':r['path']});continue
 if f.stat().st_size!=r['bytes'] or hashlib.sha256(f.read_bytes()).hexdigest()!=r['sha256']:errors.append({'mismatch':r['path']})
print(json.dumps({'scope':a.scope,'checked':len(rows),'pass':not errors,'errors':errors},indent=2));sys.exit(bool(errors))
