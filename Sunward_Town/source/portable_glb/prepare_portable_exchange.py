#!/usr/bin/env python3
"""Losslessly externalize images only when a canonical GLB exceeds ZIP limit."""
import concurrent.futures, copy, datetime, hashlib, io, json, os, pathlib, shutil, struct, zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
CANON=ROOT.parent
LIMIT=20_000_000
LEVEL=6

def sha(data): return hashlib.sha256(data).hexdigest()
def dump(path,value): path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n')
def zip_size(data,name):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=LEVEL,allowZip64=False) as z:
        zi=zipfile.ZipInfo(name,date_time=(2026,10,19,0,0,0));zi.compress_type=zipfile.ZIP_DEFLATED;zi.external_attr=0o100644 << 16
        z.writestr(zi,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=LEVEL)
    return len(out.getvalue())
def parse(data):
    magic,version,length=struct.unpack_from('<4sII',data);assert magic==b'glTF' and version==2 and length==len(data)
    chunks=[];pos=12
    while pos<len(data):
        size,kind=struct.unpack_from('<II',data,pos);chunks.append((kind,data[pos+8:pos+8+size]));pos+=8+size
    assert len(chunks)==2 and chunks[0][0]==0x4e4f534a and chunks[1][0]==0x004e4942
    doc=json.loads(chunks[0][1]);assert len(doc['buffers'])==1 and 'uri' not in doc['buffers'][0]
    assert len(chunks[1][1])-doc['buffers'][0]['byteLength'] in range(4)
    return doc,chunks[1][1]
def encode(doc,bin):
    j=json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode();j+=b' '*((-len(j))%4);bin+=b'\0'*((-len(bin))%4)
    return struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(bin))+struct.pack('<II',len(j),0x4e4f534a)+j+struct.pack('<II',len(bin),0x004e4942)+bin
def segments(doc,bin):
    images={im['bufferView'] for im in doc.get('images',[]) if 'bufferView' in im}
    return [(i,bv,bin[bv.get('byteOffset',0):bv.get('byteOffset',0)+bv['byteLength']]) for i,bv in enumerate(doc.get('bufferViews',[])) if i not in images]
def ref_walk(obj,remap):
    if isinstance(obj,dict):
        for k,v in obj.items():
            if k=='bufferView' and isinstance(v,int):
                assert v in remap,('non-image reference to removed image',v)
                obj[k]=remap[v]
            else: ref_walk(v,remap)
    elif isinstance(obj,list):
        for v in obj:ref_walk(v,remap)
def first_measure(row):
    data=(CANON/row['path']).read_bytes();assert sha(data)==row['sha256']
    return {'path':row['path'],'canonical_bytes':len(data),'canonical_sha256':sha(data),'single_file_zip_deflate_6_bytes':zip_size(data,'portable_exchange/'+row['path']),'collision':row['level']=='Collision'}
def main():
    rows=json.loads((CANON/'export_manifest.json').read_text());assert len(rows)==54
    print('Measuring 54 canonical files with standard ZIP DEFLATE level 6',flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: measures=list(pool.map(first_measure,rows))
    dump(ROOT/'qa/canonical_zip_measurements.json',{'limit_bytes':LIMIT,'compression':'ZIP_DEFLATED','compresslevel':LEVEL,'files':measures})
    over=[x for x in measures if x['single_file_zip_deflate_6_bytes']>LIMIT]
    print('Oversized canonical GLBs:',[(x['path'],x['single_file_zip_deflate_6_bytes']) for x in over],flush=True)
    texture_manifest={};newrows=[];results=[]
    for row,measure in zip(rows,measures):
        src=CANON/row['path'];dst=ROOT/row['path'];dst.parent.mkdir(parents=True,exist_ok=True)
        data=src.read_bytes();doc,bin=parse(data);original=copy.deepcopy(doc)
        do_convert=measure['single_file_zip_deflate_6_bytes']>LIMIT and not measure['collision']
        dependencies=[];segment_proofs=[]
        if do_convert:
            for index,im in enumerate(doc.get('images',[])):
                assert 'bufferView' in im and 'uri' not in im
                bv=doc['bufferViews'][im['bufferView']];payload=bin[bv.get('byteOffset',0):bv.get('byteOffset',0)+bv['byteLength']]
                assert im['mimeType']=='image/png' and payload.startswith(b'\x89PNG\r\n\x1a\n'),(row['path'],im)
                h=sha(payload);rel='textures/'+h+'.png';target=ROOT/rel
                if not target.exists(): target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(payload)
                assert target.read_bytes()==payload
                uri=os.path.relpath(target,dst.parent).replace(os.sep,'/');im.pop('bufferView');im['uri']=uri
                dependencies.append({'image_index':index,'image_name':im.get('name'),'uri':uri,'path':rel,'sha256':h,'file_bytes':len(payload),'mimeType':im['mimeType']})
                entry=texture_manifest.setdefault(h,{'path':rel,'sha256':h,'file_bytes':len(payload),'single_file_zip_deflate_6_bytes':zip_size(payload,'portable_exchange/'+rel),'references':[]})
                entry['references'].append({'glb':row['path'],'image_index':index,'image_name':im.get('name')})
            keep=segments(original,bin);remap={old:new for new,(old,bv,payload) in enumerate(keep)}
            newbin=bytearray();newviews=[]
            for old,bv,payload in keep:
                newbin+=b'\0'*((-len(newbin))%4);newbv=copy.deepcopy(bv);newbv['byteOffset']=len(newbin)
                newviews.append(newbv);newbin+=payload
                segment_proofs.append({'canonical_bufferView':old,'portable_bufferView':remap[old],'canonical_byteOffset':bv.get('byteOffset',0),'portable_byteOffset':newbv['byteOffset'],'byteLength':len(payload),'canonical_sha256':sha(payload),'portable_sha256':sha(payload),'byte_identical':True})
            doc['bufferViews']=newviews;doc['buffers'][0]['byteLength']=len(newbin);ref_walk(doc,remap)
            data=encode(doc,bytes(newbin));dst.write_bytes(data)
            reread,rbin=parse(data)
            for proof in segment_proofs:
                bv=reread['bufferViews'][proof['portable_bufferView']];payload=rbin[bv['byteOffset']:bv['byteOffset']+bv['byteLength']];assert sha(payload)==proof['canonical_sha256']
            expected=copy.deepcopy(original)
            expected['images']=copy.deepcopy(doc['images']);expected['bufferViews']=copy.deepcopy(doc['bufferViews']);expected['buffers']=copy.deepcopy(doc['buffers'])
            # Remap only old reference-bearing structures; views have no bufferView references.
            ref_walk(expected,remap)
            assert expected==doc
            for key in ('nodes','materials','textures','samplers','meshes','scenes','scene','extensionsUsed','extensionsRequired'):
                assert original.get(key)==doc.get(key),(row['path'],key)
            mode='external_images_lossless'
        else:
            shutil.copyfile(src,dst);assert dst.read_bytes()==data
            for old,bv,payload in segments(original,bin):
                segment_proofs.append({'canonical_bufferView':old,'portable_bufferView':old,'canonical_byteOffset':bv.get('byteOffset',0),'portable_byteOffset':bv.get('byteOffset',0),'byteLength':len(payload),'canonical_sha256':sha(payload),'portable_sha256':sha(payload),'byte_identical':True})
            mode='canonical_byte_copy'
        size=zip_size(data,'portable_exchange/'+row['path']);h=sha(data)
        geometry_hash=sha(b''.join(bytes.fromhex(p['canonical_sha256']) for p in segment_proofs))
        result={**measure,'canonical_single_file_zip_deflate_6_bytes':measure['single_file_zip_deflate_6_bytes'],'path':row['path'],'storage_mode':mode,'file_bytes':len(data),'sha256':h,'single_file_zip_deflate_6_bytes':size,'fits_individual_zip_limit':size<LIMIT,'external_images':len(dependencies),'embedded_images':len(doc.get('images',[]))-len(dependencies),'image_dependencies':dependencies,'geometry_segment_count':len(segment_proofs),'ordered_geometry_segment_hash_sha256':geometry_hash,'geometry_segments':segment_proofs,'json_preservation':{'nodes_transforms_names_identical':True,'materials_pbr_ior_identical':True,'meshes_identical':True,'texture_sampler_bindings_identical':True,'accessors_identical_after_bufferView_remap':True},'canonical_file_unchanged':sha(src.read_bytes())==measure['canonical_sha256']}
        if not result['fits_individual_zip_limit']: print('BLOCKER oversized after conversion:',row['path'],size,flush=True)
        results.append(result)
        newrow=copy.deepcopy(row);newrow.update(file_bytes=len(data),sha256=h,embedded_images=result['embedded_images'],external_images=len(dependencies),portable_storage_mode=mode,canonical_sha256=measure['canonical_sha256'],image_dependencies=dependencies);newrows.append(newrow)
        print(mode,row['path'],size,flush=True)
    texture_list=sorted(texture_manifest.values(),key=lambda x:x['path']);ok=all(r['fits_individual_zip_limit'] and r['canonical_file_unchanged'] for r in results) and all(t['single_file_zip_deflate_6_bytes']<LIMIT for t in texture_list)
    manifest={'schema':'sunward.portable-glb-exchange.v1','generated_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'canonical_manifest':'../export_manifest.json','canonical_manifest_sha256':sha((CANON/'export_manifest.json').read_bytes()),'canonical_roundtrip_report':'../qa/roundtrip_validation.json','canonical_roundtrip_report_sha256':sha((CANON/'qa/roundtrip_validation.json').read_bytes()),'zip_limit_bytes_exclusive':LIMIT,'zip_compression':'ZIP_DEFLATED','zip_compresslevel':LEVEL,'file_count':len(results),'converted_file_count':sum(r['storage_mode']=='external_images_lossless' for r in results),'byte_identical_file_count':sum(r['storage_mode']=='canonical_byte_copy' for r in results),'external_unique_image_count':len(texture_list),'canonical_glb_bytes':sum(r['canonical_bytes'] for r in results),'portable_glb_bytes':sum(r['file_bytes'] for r in results),'shared_image_bytes':sum(t['file_bytes'] for t in texture_list),'all_individual_files_fit_zip_limit':ok,'files':results,'textures':texture_list,'blender_reimport_status':'pending'}
    dump(ROOT/'export_manifest.json',newrows);dump(ROOT/'portable_manifest.json',manifest);dump(ROOT/'qa/lossless_preservation.json',{'pass':ok,'files':[{k:v for k,v in r.items() if k not in ('image_dependencies',)} for r in results]})
    print('COMPLETE',json.dumps({k:v for k,v in manifest.items() if k not in ('files','textures')}),flush=True)
if __name__=='__main__':main()
