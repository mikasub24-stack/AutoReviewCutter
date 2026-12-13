# Bản thử Unreal: chạy BÊN TRONG Unreal Editor (UnrealEditor-Cmd.exe <dự án> -run=pythonscript -script=...).
# Đọc các thư mục cảnh do life-unreal.py (Blender) xuất ra, dựng cho mỗi cảnh một level + một Level Sequence
# (máy quay, người có chuyển động, nắng, trời, sương), rồi ghi một hàng đợi Movie Render Queue (file manifest)
# để tiến trình Unreal thứ hai vẽ ra ảnh JPG từng khung.
# Đường dẫn việc cần làm lấy từ biến môi trường MUSE_UE_JOB (file JSON do life-unreal.cjs viết):
#   {"scenes": ["...\\s000", ...], "out": "...\\frames", "result": "...\\build.json", "root": "/Game/MuseRun"}
#   Muse chia cảnh thành nhóm: mỗi nhóm một tiến trình Unreal với "no_queue": true (chỉ dựng cảnh),
#   rồi một tiến trình cuối với "queue": [các cảnh đã dựng] chỉ để ghi hàng đợi vẽ.
import json, math, os, sys, traceback
import unreal

JOB = json.loads(open(os.environ['MUSE_UE_JOB'], encoding='utf-8').read())
ROOT = JOB.get('root', '/Game/MuseRun')
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()


def log(*a):
    unreal.log('MUSE_UE ' + ' '.join(str(x) for x in a))
    print('MUSE_UE', *a, flush=True)


# ---------- toán: trục Blender (mét, Z lên, tay phải) -> Unreal (cm, Z lên, tay trái) ----------
# Bộ nhập FBX tự đổi trục; ta đo lại bằng hộp bao của cảnh tĩnh (env_box) rồi chọn phép đổi khớp nhất,
# để máy quay và người đặt đúng chỗ dù Unreal đổi trục theo kiểu nào.
CANDIDATES = []
for perm in ((0, 1), (1, 0)):
    for sx in (1, -1):
        for sy in (1, -1):
            A = [[0, 0, 0], [0, 0, 0], [0, 0, 1]]
            A[0][perm[0]] = sx
            A[1][perm[1]] = sy
            CANDIDATES.append(A)
AX = [[1, 0, 0], [0, -1, 0], [0, 0, 1]]   # mặc định: Unreal lật trục Y


def mv(A, v):
    return [sum(A[r][c] * v[c] for c in range(3)) for r in range(3)]


def mm(A, B):
    return [[sum(A[r][k] * B[k][c] for k in range(3)) for c in range(3)] for r in range(3)]


def tr(A):
    return [[A[c][r] for c in range(3)] for r in range(3)]


def qmat(q):
    w, x, y, z = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def col(M, k):
    return [M[0][k], M[1][k], M[2][k]]


def uvec(v):
    return unreal.Vector(float(v[0]), float(v[1]), float(v[2]))


def ue_loc(v):
    return [100. * x for x in mv(AX, v)]


def rot_from_axes(xa, za):
    return unreal.MathLibrary.make_rot_from_xz(uvec(xa), uvec(za))


def ue_obj(m):
    """Biến đổi của một vật (loc, quat, scale Blender) -> (vị trí cm, Rotator, tỉ lệ) Unreal."""
    R = mm(mm(AX, qmat(m['quat'])), tr(AX))
    sc = [abs(x) for x in mv([[abs(a) for a in r] for r in AX], m['scale'])]
    return ue_loc(m['loc']), rot_from_axes(col(R, 0), col(R, 2)), sc


def ue_cam(m):
    R = qmat(m['quat'])
    fwd = mv(R, [0, 0, -1])
    up = mv(R, [0, 1, 0])
    return ue_loc(m['loc']), rot_from_axes(mv(AX, fwd), mv(AX, up))


def unwrap(prev, cur):
    if prev is None:
        return cur
    while cur - prev > 180:
        cur -= 360
    while cur - prev < -180:
        cur += 360
    return cur


# ---------- nhập FBX ----------
def legacy_fbx():
    # Unreal 5.5+ mặc định nhập FBX bằng Interchange: tắt để dùng bộ nhập FBX cũ (nhận FbxImportUI bên dưới)
    for cmd in ('Interchange.FeatureFlags.Import.FBX False', 'Interchange.FeatureFlags.Import.FBX 0'):
        try:
            unreal.SystemLibrary.execute_console_command(None, cmd)
        except Exception as e:
            log('cvar', cmd, e)


def setp(obj, name, value):
    try:
        obj.set_editor_property(name, value)
    except Exception as e:
        log('bo qua thuoc tinh', name, e)


def import_fbx(path, dest, skeletal, fps):
    ui = unreal.FbxImportUI()
    setp(ui, 'import_mesh', True)
    setp(ui, 'import_materials', True)
    setp(ui, 'import_textures', True)
    setp(ui, 'create_physics_asset', False)
    setp(ui, 'automated_import_should_detect_type', False)
    if skeletal:
        setp(ui, 'import_as_skeletal', True)
        setp(ui, 'mesh_type_to_import', unreal.FBXImportType.FBXIT_SKELETAL_MESH)
        setp(ui, 'import_animations', True)
        ad = ui.get_editor_property('anim_sequence_import_data')
        setp(ad, 'animation_length', unreal.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        setp(ad, 'import_bone_tracks', True)
        setp(ad, 'use_default_sample_rate', False)
        setp(ad, 'custom_sample_rate', int(fps))
        setp(ad, 'remove_redundant_keys', False)
        sd = ui.get_editor_property('skeletal_mesh_import_data')
        setp(sd, 'import_morph_targets', False)
        setp(sd, 'use_t0_as_ref_pose', False)
    else:
        setp(ui, 'import_as_skeletal', False)
        setp(ui, 'mesh_type_to_import', unreal.FBXImportType.FBXIT_STATIC_MESH)
        setp(ui, 'import_animations', False)
        sd = ui.get_editor_property('static_mesh_import_data')
        setp(sd, 'combine_meshes', True)
        setp(sd, 'generate_lightmap_u_vs', False)
        setp(sd, 'auto_generate_collision', False)
        setp(sd, 'build_nanite', True)          # cảnh tĩnh rất nhiều đa giác: Nanite vẽ nhanh
    t = unreal.AssetImportTask()
    t.set_editor_property('filename', path)
    t.set_editor_property('destination_path', dest)
    t.set_editor_property('automated', True)
    t.set_editor_property('replace_existing', True)
    t.set_editor_property('save', True)
    t.set_editor_property('options', ui)
    TOOLS.import_asset_tasks([t])
    got = [unreal.load_asset(p) for p in (t.get_editor_property('imported_object_paths') or [])]
    if not got:   # một số bản không trả danh sách: đọc lại thư mục
        got = [unreal.load_asset(p) for p in unreal.EditorAssetLibrary.list_assets(dest, recursive=True)]
    return [g for g in got if g]


def first(objs, cls):
    return next((o for o in objs if isinstance(o, cls)), None)


# ---------- dựng một cảnh ----------
def les():
    return unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def eas():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def spawn(cls, loc=(0, 0, 0), rot=None):
    return eas().spawn_actor_from_class(cls, uvec(loc), rot or unreal.Rotator(0, 0, 0))


def add_keys(section, frames_vals):
    """frames_vals: danh sách 9 dãy (vị trí xyz, xoay roll/pitch/yaw, tỉ lệ xyz) hoặc None để bỏ qua kênh."""
    chans = section.get_all_channels()
    for ch, vals in zip(chans, frames_vals):
        if vals is None:
            continue
        for k, v in enumerate(vals):
            ch.add_key(unreal.FrameNumber(k), float(v), interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)


def binding_id(seq, b):
    for f in (lambda: seq.get_portable_binding_id(seq, b), lambda: unreal.MovieSceneSequenceExtensions.get_portable_binding_id(seq, seq, b),
              lambda: seq.make_binding_id(b, unreal.MovieSceneObjectBindingSpace.LOCAL), lambda: b.get_binding_id()):
        try:
            return f()
        except Exception:
            pass
    raise RuntimeError('Không lấy được mã gắn máy quay')


def float_track(binding, prop, path, vals):
    t = binding.add_track(unreal.MovieSceneFloatTrack)
    t.set_property_name_and_path(prop, path)
    s = t.add_section()
    s.set_range(0, len(vals))
    ch = s.get_all_channels()[0]
    for k, v in enumerate(vals):
        ch.add_key(unreal.FrameNumber(k), float(v), interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)


def add_sky(shot):
    """Trời, nắng, sương theo shot.json."""
    sky = shot.get('sky') or {}
    sun = sky.get('sun') or {'dir': [-.5, .4, -.6], 'color': [1, .95, .85], 'energy': 3.}
    rainy = 'rain' in str(shot.get('weather') or '')
    d = mv(AX, sun['dir'])
    sl = spawn(unreal.DirectionalLight, rot=rot_from_axes(d, [0, 0, 1] if abs(d[2]) < .99 else [1, 0, 0]))
    lc = sl.get_component_by_class(unreal.DirectionalLightComponent)
    setp(lc, 'intensity', 2.5 if rainy else (6. if shot.get('tod') in ('morning', 'evening') else 10.))
    setp(lc, 'light_color', unreal.Color(*[int(max(0, min(255, c * 255))) for c in sun['color']], 255))
    setp(lc, 'atmosphere_sun_light', True)
    setp(lc, 'cast_shadows', True)
    spawn(unreal.SkyAtmosphere)
    skl = spawn(unreal.SkyLight)
    sc = skl.get_component_by_class(unreal.SkyLightComponent)
    setp(sc, 'real_time_capture', True)
    setp(sc, 'mobility', unreal.ComponentMobility.MOVABLE)
    fog = spawn(unreal.ExponentialHeightFog)
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    haze = float(sky.get('haze') or 0.)
    setp(fc, 'fog_density', max(.01, min(.12, haze * 6. + (.04 if rainy else .015))))
    for name in ('enable_volumetric_fog', 'volumetric_fog'):   # UE 5.9 đổi tên (log máy Tâm: không có 'volumetric_fog')
        try:
            fc.set_editor_property(name, True)
            break
        except Exception as e:
            log('bo qua thuoc tinh', name, e)
    sk = sky.get('sky') or [.6, .65, .7]
    setp(fc, 'fog_inscattering_luminance', unreal.LinearColor(sk[0] * .5, sk[1] * .5, sk[2] * .5, 1.))
    ppv = spawn(unreal.PostProcessVolume)
    setp(ppv, 'unbound', True)


def add_camera(shot, W, H):
    cam = spawn(unreal.CineCameraActor)
    cc = cam.get_cine_camera_component()
    sw = float(shot.get('sensor') or 36.)
    fb = cc.get_editor_property('filmback')
    if shot.get('sensor_fit') == 'VERTICAL':
        setp(fb, 'sensor_height', sw)
        setp(fb, 'sensor_width', sw * W / H)
    else:
        setp(fb, 'sensor_width', sw)
        setp(fb, 'sensor_height', sw * H / W)
    cc.set_editor_property('filmback', fb)
    fs = cc.get_editor_property('focus_settings')
    use_dof = any(f.get('focus') for f in shot['cam'])
    setp(fs, 'focus_method', unreal.CameraFocusMethod.MANUAL if use_dof else unreal.CameraFocusMethod.DISABLE)
    cc.set_editor_property('focus_settings', fs)
    return cam, cc, use_dof


def camera_sequence(dest, shot, cam, cc, use_dof, n, fps):
    """Level Sequence của cảnh: máy quay (vị trí, hướng, tiêu cự, lấy nét) từng khung và đường cắt máy quay."""
    seq = TOOLS.create_asset('Seq', dest, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    # Giữ độ phân giải nhịp mặc định của Unreal (24000/giây): nếu đặt bằng đúng fps, Movie Render Queue tính ra cảnh dài 0 khung
    # và kết thúc ngay mà không vẽ gì (lỗi gặp trên Unreal 5.9). Mọi khoá và khoảng dưới đây đều tính theo khung hiển thị (fps).
    seq.set_display_rate(unreal.FrameRate(fps, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(n)
    cb = seq.add_possessable(cam)
    locs, rots = [], []
    pr = [None, None, None]
    for f in shot['cam']:
        L, R = ue_cam(f['cam'])
        locs.append(L)
        v = [unwrap(pr[0], R.roll), unwrap(pr[1], R.pitch), unwrap(pr[2], R.yaw)]
        pr = v
        rots.append(v)
    ts = cb.add_track(unreal.MovieScene3DTransformTrack).add_section()
    ts.set_range(0, n)
    add_keys(ts, [[l[0] for l in locs], [l[1] for l in locs], [l[2] for l in locs], [r[0] for r in rots], [r[1] for r in rots], [r[2] for r in rots], None, None, None])
    ccb = seq.add_possessable(cc)
    float_track(ccb, 'CurrentFocalLength', 'CurrentFocalLength', [f['lens'] for f in shot['cam']])
    if use_dof:
        float_track(ccb, 'ManualFocusDistance', 'FocusSettings.ManualFocusDistance', [max(10., f['focus'] * 100.) for f in shot['cam']])
        float_track(ccb, 'CurrentAperture', 'CurrentAperture', [max(1.2, f['fstop']) for f in shot['cam']])
    cut = seq.add_track(unreal.MovieSceneCameraCutTrack)
    cs = cut.add_section()
    cs.set_range(0, n)
    cs.set_camera_binding_id(binding_id(seq, cb))
    log('pham vi', seq.get_playback_start(), seq.get_playback_end(), 'khung, cat may', cs.get_start_frame(), cs.get_end_frame())
    return seq


def build_scene(sdir, idx):
    global AX
    shot = json.loads(open(os.path.join(sdir, 'shot.json'), encoding='utf-8').read())
    n, fps, W, H = shot['frames'], int(shot['fps']), int(shot['W']), int(shot['H'])
    name = 'S%03d' % shot['scene']
    dest = ROOT + '/' + name
    log('canh', name, n, 'khung')
    # cảnh tĩnh
    env = import_fbx(os.path.join(sdir, 'env.fbx'), dest + '/Env', False, fps)
    sm = first(env, unreal.StaticMesh)
    if sm is None:
        raise RuntimeError('Không nhập được env.fbx')
    # đo trục: hộp bao Unreal so với hộp bao Blender
    try:
        b = sm.get_bounds()
        c_ue, e_ue = b.origin, b.box_extent
        lo, hi = shot['env_box']['lo'], shot['env_box']['hi']
        c_bl = [(lo[k] + hi[k]) * 50. for k in range(3)]
        e_bl = [(hi[k] - lo[k]) * 50. for k in range(3)]
        best = None
        for A in CANDIDATES:
            c = mv(A, c_bl)
            e = [abs(x) for x in mv(A, e_bl)]
            err = abs(c[0] - c_ue.x) + abs(c[1] - c_ue.y) + abs(c[2] - c_ue.z) + abs(e[0] - e_ue.x) + abs(e[1] - e_ue.y) + abs(e[2] - e_ue.z)
            if best is None or err < best[0]:
                best = (err, A)
        AX = best[1]
        log('truc', AX, 'sai so cm', round(best[0], 1))
    except Exception as e:
        log('khong do duoc truc, dung mac dinh', e)
    les().new_level(dest + '/Map')
    world_path = dest + '/Map'
    ea = spawn(unreal.StaticMeshActor)
    ea.static_mesh_component.set_static_mesh(sm)
    ea.set_actor_label('MuseEnv')
    add_sky(shot)
    cam, cc, use_dof = add_camera(shot, W, H)
    # người
    acts = []
    for a in shot['actors']:
        got = import_fbx(os.path.join(sdir, a['fbx']), dest + '/' + a['id'], True, fps)
        skm = first(got, unreal.SkeletalMesh)
        anim = first(got, unreal.AnimSequence)
        if skm is None:
            log('khong nhap duoc nguoi', a['id'])
            continue
        act = spawn(unreal.SkeletalMeshActor)
        comp = act.get_component_by_class(unreal.SkeletalMeshComponent)
        comp.set_skinned_asset_and_update(skm) if hasattr(comp, 'set_skinned_asset_and_update') else comp.set_skeletal_mesh(skm)
        act.set_actor_label('Muse_' + a['id'])
        acts.append((a, act, anim))
        log('nguoi', a['id'], 'hoat anh' if anim else 'KHONG co hoat anh')
    seq = camera_sequence(dest, shot, cam, cc, use_dof, n, fps)
    for a, act, anim in acts:
        ab = seq.add_possessable(act)
        if anim is not None:
            asec = ab.add_track(unreal.MovieSceneSkeletalAnimationTrack).add_section()
            asec.set_range(0, n)
            p = asec.get_editor_property('params')
            p.set_editor_property('animation', anim)
            asec.set_editor_property('params', p)
        L, R, S = [], [], []
        pr = [None, None, None]
        for f in shot['cam']:
            m = f['act'].get(a['id'])
            loc, rot, sc3 = ue_obj(m)
            L.append(loc)
            v = [unwrap(pr[0], rot.roll), unwrap(pr[1], rot.pitch), unwrap(pr[2], rot.yaw)]
            pr = v
            R.append(v)
            S.append(sc3)
        s = ab.add_track(unreal.MovieScene3DTransformTrack).add_section()
        s.set_range(0, n)
        add_keys(s, [[x[0] for x in L], [x[1] for x in L], [x[2] for x in L], [x[0] for x in R], [x[1] for x in R], [x[2] for x in R],
                     [x[0] for x in S], [x[1] for x in S], [x[2] for x in S]])
    unreal.EditorAssetLibrary.save_loaded_asset(seq)
    les().save_current_level()
    return {'name': name, 'scene': shot['scene'], 'frames': n, 'fps': fps, 'W': W, 'H': H, 'map': world_path, 'seq': seq.get_path_name()}


def make_queue(built):
    queue = unreal.new_object(unreal.MoviePipelineQueue)
    for b in built:
        job = queue.allocate_new_job(unreal.MoviePipelineExecutorJob)
        job.set_editor_property('job_name', b['name'])
        job.set_editor_property('sequence', unreal.SoftObjectPath(b['seq']))
        job.set_editor_property('map', unreal.SoftObjectPath(b['map']))
        cfg = job.get_configuration()
        out = cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
        b['out'] = os.path.join(JOB['out'], b['name'])
        os.makedirs(b['out'], exist_ok=True)
        setp(out, 'output_directory', unreal.DirectoryPath(b['out']))
        setp(out, 'file_name_format', '{frame_number}')
        setp(out, 'output_resolution', unreal.IntPoint(b['W'], b['H']))
        setp(out, 'zero_pad_frame_numbers', 7)
        setp(out, 'frame_number_offset', 1)
        setp(out, 'use_custom_frame_rate', True)
        setp(out, 'output_frame_rate', unreal.FrameRate(b['fps'], 1))
        setp(out, 'override_existing_output', True)
        # Ép khoảng vẽ đúng số khung của cảnh, không phụ thuộc cách Unreal làm tròn khoảng phát của Level Sequence
        setp(out, 'use_custom_playback_range', True)
        setp(out, 'custom_start_frame', 0)
        setp(out, 'custom_end_frame', b['frames'])
        cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
        cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_JPG)
        aa = cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
        setp(aa, 'spatial_sample_count', 1)
        setp(aa, 'temporal_sample_count', 1)
        setp(aa, 'engine_warm_up_count', 32)     # Lumen cần vài chục khung để ánh sáng hắt ổn định trước khung đầu
        setp(aa, 'render_warm_up_count', 32)
        setp(aa, 'render_warm_up_frames', True)
        cfg.find_or_add_setting_by_class(unreal.MoviePipelineGameOverrideSetting)
    res = unreal.MoviePipelineEditorLibrary.save_queue_to_manifest_file(queue)
    path = next((x for x in (res if isinstance(res, (tuple, list)) else [res]) if isinstance(x, str)), None)
    if not path:
        raise RuntimeError('Không ghi được hàng đợi vẽ: %r' % (res,))
    # Truyền nguyên đường dẫn thư viện trả về, giống hệt cách Movie Render Queue tự mở tiến trình vẽ riêng
    # (đường dẫn này có thể tính từ thư mục Saved của dự án; đổi sang đường dẫn tuyệt đối làm tiến trình vẽ không đọc được hàng đợi).
    full = unreal.Paths.convert_relative_path_to_full(path)
    log('MANIFEST', path, '->', full)
    return path, full


def build_warm():
    """Cảnh mẫu để dịch shader lần đầu: đất, khối, cầu, trời, nắng, sương, máy quay lia chậm 8 khung."""
    dest = ROOT + '/Warm'
    W, H, fps, n = 1280, 720, 15, 8
    les().new_level(dest + '/Map')
    shapes = [('/Engine/BasicShapes/Plane', (0, 0, 0), (60, 60, 1)), ('/Engine/BasicShapes/Cube', (400, 0, 50), (1, 1, 1)),
              ('/Engine/BasicShapes/Sphere', (450, 150, 50), (1, 1, 1)), ('/Engine/BasicShapes/Cylinder', (500, -150, 100), (.5, .5, 2))]
    for path, loc, sc in shapes:
        a = spawn(unreal.StaticMeshActor, loc)
        a.static_mesh_component.set_static_mesh(unreal.load_asset(path))
        a.set_actor_scale3d(uvec(sc))
    shot = {'weather': 'rain', 'tod': 'morning', 'sky': {'haze': .004}, 'cam': []}
    for k in range(n):   # máy quay Blender đứng ở gốc, nhìn theo +X (đổi sang trục Blender để dùng chung hàm)
        shot['cam'].append({'cam': {'loc': [0., -k * .05, 1.6], 'quat': [.5, .5, -.5, -.5], 'scale': [1, 1, 1]}, 'lens': 30., 'focus': 0., 'fstop': 8.})
    add_sky(shot)
    cam, cc, use_dof = add_camera(shot, W, H)
    seq = camera_sequence(dest, shot, cam, cc, use_dof, n, fps)
    unreal.EditorAssetLibrary.save_loaded_asset(seq)
    les().save_current_level()
    return {'name': 'WARM', 'scene': 0, 'frames': n, 'fps': fps, 'W': W, 'H': H, 'map': dest + '/Map', 'seq': seq.get_path_name()}


def main():
    legacy_fbx()
    if JOB.get('queue'):   # chỉ ghi hàng đợi vẽ từ các cảnh đã dựng ở những lần chạy trước (mỗi lần một nhóm cảnh)
        built = JOB['queue']
    else:
        built = [build_warm()] if JOB.get('warm') else []
        for k, sdir in enumerate(JOB['scenes']):
            b = build_scene(sdir, k)
            built.append(b)
            # lưu ngay thư mục của cảnh này (không lưu cả ROOT: lưu cả thư mục sẽ nạp lại cảnh của các nhóm trước vào bộ nhớ)
            unreal.EditorAssetLibrary.save_directory(ROOT + '/' + b['name'], only_if_is_dirty=False, recursive=True)
            try:
                unreal.SystemLibrary.collect_garbage()   # trả bộ nhớ của cảnh vừa dựng (máy Tâm hết RAM ở cảnh 50/55)
            except Exception as e:
                log('khong don duoc bo nho', e)
        if JOB.get('warm'):
            unreal.EditorAssetLibrary.save_directory(ROOT, only_if_is_dirty=False, recursive=True)
    if JOB.get('no_queue'):
        open(JOB['result'], 'w', encoding='utf-8').write(json.dumps({'ok': True, 'scenes': built}))
        log('XONG NHOM', len(built))
        return
    manifest, manifest_full = make_queue(built)
    open(JOB['result'], 'w', encoding='utf-8').write(json.dumps({'ok': True, 'manifest': manifest, 'manifest_full': manifest_full, 'scenes': built}))
    log('XONG', manifest)


try:
    main()
except Exception:
    err = traceback.format_exc()
    log('LOI', err)
    try:
        open(JOB['result'], 'w', encoding='utf-8').write(json.dumps({'ok': False, 'error': err[-3000:]}))
    except Exception:
        pass
