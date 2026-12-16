from pathlib import Path
import json,struct

def preserve_ior_glb(path, iors):
 data=path.read_bytes();chunks=[];off=12
 while off<len(data):
  size,kind=struct.unpack_from('<II',data,off);chunks.append((kind,data[off+8:off+8+size]));off+=8+size
 doc=json.loads(chunks[0][1]);changed=False
 for m in doc.get('materials',[]):
  ior=iors.get(m.get('name'))
  if ior is not None and abs(ior-1.5)>1e-7 and 'KHR_materials_unlit' not in m.get('extensions',{}):
   m.setdefault('extensions',{})['KHR_materials_ior']={'ior':ior};changed=True
 if not changed:return
 used=doc.setdefault('extensionsUsed',[])
 if 'KHR_materials_ior' not in used:used.append('KHR_materials_ior')
 raw=json.dumps(doc,separators=(',',':')).encode();raw+=b' '*((-len(raw))%4);chunks[0]=(0x4E4F534A,raw)
 body=b''.join(struct.pack('<II',len(raw),kind)+raw for kind,raw in chunks)
 path.write_bytes(struct.pack('<4sII',b'glTF',2,12+len(body))+body)
