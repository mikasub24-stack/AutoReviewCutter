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


def fix_materials(dest):
    """Vật liệu có độ trong (tóc, lông mày, lá cây) bộ nhập FBX đặt kiểu trong suốt: Unreal sắp lớp sai, tóc như kính mờ, không nhận ánh sáng hắt.
    Đổi sang kiểu cắt theo mặt nạ (Masked), hai mặt, nối kênh độ trong vào mặt nạ."""
    mel = unreal.MaterialEditingLibrary
    n = 0
    for p in unreal.EditorAssetLibrary.list_assets(dest, recursive=True):
        m = unreal.load_asset(p)
        if not isinstance(m, unreal.Material):
            continue
        try:
            if m.get_editor_property('blend_mode') != unreal.BlendMode.BLEND_TRANSLUCENT:
                continue
            node = mel.get_material_property_input_node(m, unreal.MaterialProperty.MP_OPACITY)
            out = 'A'
            if hasattr(mel, 'get_material_property_input_node_output_name'):
                out = mel.get_material_property_input_node_output_name(m, unreal.MaterialProperty.MP_OPACITY) or 'A'
            m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_MASKED)
            m.set_editor_property('two_sided', True)
            setp(m, 'opacity_mask_clip_value', .4)
            if node is not None:
                mel.connect_material_property(node, out, unreal.MaterialProperty.MP_OPACITY_MASK)
            mel.recompile_material(m)
            unreal.EditorAssetLibrary.save_loaded_asset(m)
            n += 1
        except Exception as e:
            log('bo qua vat lieu', p, e)
    log('vat lieu trong suot -> masked', n)


def first(objs, cls):
    return next((o for o in objs if isinstance(o, cls)), None)


# ---------- dựng một cảnh ----------
def les():
    return unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def eas():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def spawn(cls, loc=(0, 0, 0), rot=None):
    return eas().spawn_actor_from_class(cls, uvec(loc), rot or unreal.Rotator(0, 0, 0))


def add_keys(section, frames_vals, start=0):
    """frames_vals: danh sách 9 dãy (vị trí xyz, xoay roll/pitch/yaw, tỉ lệ xyz) hoặc None để bỏ qua kênh; khoá đầu ở khung start."""
    chans = section.get_all_channels()
    for ch, vals in zip(chans, frames_vals):
        if vals is None:
            continue
        for k, v in enumerate(vals):
            ch.add_key(unreal.FrameNumber(start + k), float(v), interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)


def binding_id(seq, b):
    for f in (lambda: seq.get_portable_binding_id(seq, b), lambda: unreal.MovieSceneSequenceExtensions.get_portable_binding_id(seq, seq, b),
              lambda: seq.make_binding_id(b, unreal.MovieSceneObjectBindingSpace.LOCAL), lambda: b.get_binding_id()):
        try:
            return f()
        except Exception:
            pass
    raise RuntimeError('Không lấy được mã gắn máy quay')


def float_track(binding, prop, path, vals, start=0):
    t = binding.add_track(unreal.MovieSceneFloatTrack)
    t.set_property_name_and_path(prop, path)
    s = t.add_section()
    s.set_range(start, start + len(vals))
    ch = s.get_all_channels()[0]
    for k, v in enumerate(vals):
        ch.add_key(unreal.FrameNumber(start + k), float(v), interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)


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
    # sương nhẹ hơn hẳn bản cũ (0,01–0,12): video Tâm 14/12 cả cảnh xám bạc như phủ sương dày
    setp(fc, 'fog_density', max(.004, min(.04, haze * 2. + (.03 if rainy else .008))))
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
    look(ppv)


def look(ppv):
    """Hậu kỳ: tắt nhoè chuyển động (máy quay nhảy giữa các góc làm nhoè cả khung), tắt viền tối, không hạt phim;
    sáng tự động bắt nhanh để không tối dần rồi sáng dần sau mỗi lần cắt; màu đậm và tương phản hơn một chút (video cũ xám bạc)."""
    ps = ppv.get_editor_property('settings')
    for k, v in (('motion_blur_amount', 0.), ('vignette_intensity', 0.), ('film_grain_intensity', 0.),
                 ('auto_exposure_speed_up', 20.), ('auto_exposure_speed_down', 20.), ('auto_exposure_bias', .3),
                 ('color_saturation', unreal.Vector4(1.12, 1.12, 1.12, 1.)), ('color_contrast', unreal.Vector4(1.08, 1.08, 1.08, 1.))):
        setp(ps, 'override_' + k, True)
        setp(ps, k, v)
    ppv.set_editor_property('settings', ps)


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


def shot_cuts(cams, gap=3):
    """Khung bắt đầu mỗi góc máy: máy quay nhảy xa (> 0,6 m), quay gắt (> 20 độ) hoặc đổi tiêu cự hẳn giữa hai khung liền nhau."""
    out, prev = [0], None
    for k, f in enumerate(cams):
        L, q, lens = f['cam']['loc'], f['cam']['quat'], float(f['lens'])
        if prev is not None:
            dl = math.sqrt(sum((a - b) ** 2 for a, b in zip(L, prev[0])))
            dq = min(1., abs(sum(a * b for a, b in zip(q, prev[1]))))
            if (dl > .6 or 2 * math.acos(dq) > .35 or abs(lens - prev[2]) > 6.) and k - out[-1] >= gap:
                out.append(k)
        prev = (L, q, lens)
    return out


def camera_sequence(dest, shot, cam, cc, use_dof, n, fps):
    """Level Sequence của cảnh: mỗi góc máy một máy quay riêng (vị trí, hướng, tiêu cự, lấy nét từng khung) và một đoạn cắt máy quay.
    Một máy quay nhảy chỗ giữa các góc làm Unreal trộn khung trước vào khung sau (bóng mờ, nhoè); đổi máy quay thì Unreal biết là cắt cảnh."""
    seq = TOOLS.create_asset('Seq', dest, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    # Giữ độ phân giải nhịp mặc định của Unreal (24000/giây): nếu đặt bằng đúng fps, Movie Render Queue tính ra cảnh dài 0 khung
    # và kết thúc ngay mà không vẽ gì (lỗi gặp trên Unreal 5.9). Mọi khoá và khoảng dưới đây đều tính theo khung hiển thị (fps).
    seq.set_display_rate(unreal.FrameRate(fps, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(n)
    cams = shot['cam'][:n]
    starts = shot_cuts(cams) if shot.get('W') else [0]
    cut = seq.add_track(unreal.MovieSceneCameraCutTrack)
    for j, s0 in enumerate(starts):
        s1 = starts[j + 1] if j + 1 < len(starts) else n
        if j:
            cam, cc, _ = add_camera(shot, int(shot['W']), int(shot['H']))
        cam.set_actor_label('MuseCam_%02d' % j)
        cb = seq.add_possessable(cam)
        locs, rots = [], []
        pr = [None, None, None]
        for f in cams[s0:s1]:
            L, R = ue_cam(f['cam'])
            locs.append(L)
            v = [unwrap(pr[0], R.roll), unwrap(pr[1], R.pitch), unwrap(pr[2], R.yaw)]
            pr = v
            rots.append(v)
        ts = cb.add_track(unreal.MovieScene3DTransformTrack).add_section()
        ts.set_range(s0, s1)
        add_keys(ts, [[l[0] for l in locs], [l[1] for l in locs], [l[2] for l in locs], [r[0] for r in rots], [r[1] for r in rots], [r[2] for r in rots], None, None, None], s0)
        ccb = seq.add_possessable(cc)
        float_track(ccb, 'CurrentFocalLength', 'CurrentFocalLength', [f['lens'] for f in cams[s0:s1]], s0)
        if use_dof:
            float_track(ccb, 'ManualFocusDistance', 'FocusSettings.ManualFocusDistance', [max(10., f['focus'] * 100.) for f in cams[s0:s1]], s0)
            float_track(ccb, 'CurrentAperture', 'CurrentAperture', [max(1.2, f['fstop']) for f in cams[s0:s1]], s0)
        cs = cut.add_section()
        cs.set_range(s0, s1)
        cs.set_camera_binding_id(binding_id(seq, cb))
    log('pham vi', seq.get_playback_start(), seq.get_playback_end(), 'khung, goc may', len(starts), starts)
    return seq


def key_transform(ab, shot, aid, n):
    """Vị trí, hướng, tỉ lệ của một người theo shot.json, khoá từng khung."""
    L, R, S = [], [], []
    pr = [None, None, None]
    for f in shot['cam']:
        loc, rot, sc3 = ue_obj(f['act'].get(aid))
        L.append(loc)
        v = [unwrap(pr[0], rot.roll), unwrap(pr[1], rot.pitch), unwrap(pr[2], rot.yaw)]
        pr = v
        R.append(v)
        S.append(sc3)
    s = ab.add_track(unreal.MovieScene3DTransformTrack).add_section()
    s.set_range(0, n)
    add_keys(s, [[x[0] for x in L], [x[1] for x in L], [x[2] for x in L], [x[0] for x in R], [x[1] for x in R], [x[2] for x in R],
                 [x[0] for x in S], [x[1] for x in S], [x[2] for x in S]])


def tick_rate(seq):
    """Số nhịp mỗi giây của Level Sequence (độ dời trong hoạt ảnh tính theo nhịp này)."""
    for f in (lambda: seq.get_tick_resolution(), lambda: unreal.MovieSceneSequenceExtensions.get_tick_resolution(seq)):
        try:
            r = f()
            return float(r.numerator) / float(r.denominator)
        except Exception:
            pass
    return 24000.


CROWD = {}
FXM = {}
FX_LOOK = {   # loại hiệu ứng: (phát sáng?, màu, độ đục, độ sáng)
    'fire': (True, (1., .42, .10), .85, 30.), 'blast': (True, (1., .50, .16), .9, 35.), 'flash': (True, (1., .85, .60), .9, 60.),
    'muzzle': (True, (1., .78, .40), .95, 90.), 'smoke': (False, (.16, .16, .16), .7, 0.), 'dirt': (False, (.24, .17, .10), .85, 0.),
    'dust': (False, (.48, .42, .34), .45, 0.), 'spray': (False, (.86, .90, .95), .6, 0.), 'chunk': (False, (.20, .15, .10), 1., 0.),
}


def fx_parent(glow):
    """Vật liệu gốc cho hiệu ứng: mờ dần ra mép (Fresnel), mờ khi chạm đất (DepthFade); lửa tự phát sáng, khói nhận ánh sáng."""
    name = 'M_MuseGlow' if glow else 'M_MuseSmoke'
    path = ROOT + '/Fx/' + name
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.load_asset(path)
    mel = unreal.MaterialEditingLibrary
    m = TOOLS.create_asset(name, ROOT + '/Fx', unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_TRANSLUCENT)
    if glow:
        m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_UNLIT)
    col = mel.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -700, 0)
    col.set_editor_property('parameter_name', 'Color')
    op = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -700, 300)
    op.set_editor_property('parameter_name', 'Opacity')
    op.set_editor_property('default_value', .8)
    fr = mel.create_material_expression(m, unreal.MaterialExpressionFresnel, -700, 450)
    setp(fr, 'exponent', 1.6)
    om = mel.create_material_expression(m, unreal.MaterialExpressionOneMinus, -500, 450)
    mul = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -300, 350)
    df = mel.create_material_expression(m, unreal.MaterialExpressionDepthFade, -150, 350)
    setp(df, 'fade_distance_default', 80.)
    mel.connect_material_expressions(fr, '', om, '')
    mel.connect_material_expressions(om, '', mul, 'A')
    mel.connect_material_expressions(op, '', mul, 'B')
    mel.connect_material_expressions(mul, '', df, 'Opacity')
    mel.connect_material_property(df, '', unreal.MaterialProperty.MP_OPACITY)
    if glow:
        gl = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -700, 150)
        gl.set_editor_property('parameter_name', 'Glow')
        gl.set_editor_property('default_value', 30.)
        em = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -400, 50)
        mel.connect_material_expressions(col, '', em, 'A')
        mel.connect_material_expressions(gl, '', em, 'B')
        mel.connect_material_property(em, '', unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    else:
        mel.connect_material_property(col, '', unreal.MaterialProperty.MP_BASE_COLOR)
    mel.recompile_material(m)
    unreal.EditorAssetLibrary.save_loaded_asset(m)
    return m


def fx_material(kind):
    if kind in FXM:
        return FXM[kind]
    glow, c, op, g = FX_LOOK.get(kind, FX_LOOK['smoke'])
    name = 'MI_Fx_' + kind
    path = ROOT + '/Fx/' + name
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        mi = unreal.load_asset(path)
    else:
        mel = unreal.MaterialEditingLibrary
        mi = TOOLS.create_asset(name, ROOT + '/Fx', unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, fx_parent(glow))
        mel.set_material_instance_vector_parameter_value(mi, 'Color', unreal.LinearColor(c[0], c[1], c[2], 1.))
        mel.set_material_instance_scalar_parameter_value(mi, 'Opacity', op)
        if glow:
            mel.set_material_instance_scalar_parameter_value(mi, 'Glow', g)
        unreal.EditorAssetLibrary.save_loaded_asset(mi)
    FXM[kind] = mi
    return mi


def crowd_template(path, fps):
    """Nhập người mẫu của lính nền một lần cho cả lượt (dùng lại ở các cảnh sau, kể cả lượt trước đã nhập)."""
    if path in CROWD:
        return CROWD[path]
    dest = ROOT + '/Crowd/' + os.path.splitext(os.path.basename(path))[0]
    got = [unreal.load_asset(p) for p in unreal.EditorAssetLibrary.list_assets(dest, recursive=True)] if unreal.EditorAssetLibrary.does_directory_exist(dest) else []
    skm, anim = first(got, unreal.SkeletalMesh), first(got, unreal.AnimSequence)
    if skm is None or anim is None:
        if not os.path.exists(path):
            log('thieu nguoi mau linh nen', path)
            CROWD[path] = None
            return None
        got = import_fbx(path, dest, True, fps)
        fix_materials(dest)
        skm, anim = first(got, unreal.SkeletalMesh), first(got, unreal.AnimSequence)
    CROWD[path] = (skm, anim) if skm is not None and anim is not None else None
    log('nguoi mau linh nen', dest, 'co' if CROWD[path] else 'KHONG nhap duoc')
    return CROWD[path]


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
    # lính nền: người mẫu có khung xương (dùng chung mọi cảnh), mỗi lính một bản, động tác theo đoạn trong shot.json
    crowd = []
    for c in shot.get('crowd') or ():
        tm = crowd_template(os.path.normpath(os.path.join(sdir, c['fbx'])), fps)
        if tm is None:
            continue
        skm, anim = tm
        act = spawn(unreal.SkeletalMeshActor)
        comp = act.get_component_by_class(unreal.SkeletalMeshComponent)
        comp.set_skinned_asset_and_update(skm) if hasattr(comp, 'set_skinned_asset_and_update') else comp.set_skeletal_mesh(skm)
        act.set_actor_label('Muse_' + c['id'])
        crowd.append((c, act, anim))
    if shot.get('crowd'):
        log('linh nen', len(crowd), '/', len(shot['crowd']))
    # vật chuyển động (xe, tàu, chim): mỗi vật một tài sản, vị trí từng khung
    movers = []
    for mv_ in shot.get('movers') or ():
        try:
            got = import_fbx(os.path.join(sdir, mv_['fbx']), dest + '/Mv/' + mv_['id'], False, fps)
            sm_ = first(got, unreal.StaticMesh)
            if sm_ is None:
                continue
            act = spawn(unreal.StaticMeshActor)
            mc = act.static_mesh_component
            setp(mc, 'mobility', unreal.ComponentMobility.MOVABLE)
            mc.set_static_mesh(sm_)
            act.set_actor_label('Muse_' + mv_['id'])
            movers.append((mv_, act))
        except Exception as e:
            log('bo qua vat chuyen dong', mv_.get('id'), e)
    # hiệu ứng trận đánh: khối cầu vật liệu mờ (lửa phát sáng, khói, đất, bụi, nước bắn), mảnh vỡ; đèn chớp nổ
    fxs = []
    for e in shot.get('fx') or ():
        try:
            act = spawn(unreal.StaticMeshActor)
            mc = act.static_mesh_component
            setp(mc, 'mobility', unreal.ComponentMobility.MOVABLE)
            mc.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube' if e['kind'] == 'chunk' else '/Engine/BasicShapes/Sphere'))
            mc.set_material(0, fx_material(e['kind']))
            setp(mc, 'cast_shadow', e['kind'] == 'chunk')
            act.set_actor_label('MuseFx_' + e['id'])
            fxs.append((e, act))
        except Exception as ex:
            log('bo qua hieu ung', e.get('id'), ex)
    fl = None
    if shot.get('flash'):
        fl = spawn(unreal.PointLight)
        lc_ = fl.get_component_by_class(unreal.PointLightComponent)
        setp(lc_, 'mobility', unreal.ComponentMobility.MOVABLE)
        setp(lc_, 'attenuation_radius', 4000.)
        setp(lc_, 'light_color', unreal.Color(255, 170, 90, 255))
        setp(lc_, 'intensity', 0.)
    if shot.get('movers') or shot.get('fx'):
        log('vat chuyen dong', len(movers), 'hieu ung', len(fxs), 'den chop', 'co' if fl else 'khong')
    fix_materials(dest)
    seq = camera_sequence(dest, shot, cam, cc, use_dof, n, fps)
    for a, act, anim in acts:
        ab = seq.add_possessable(act)
        if anim is not None:
            asec = ab.add_track(unreal.MovieSceneSkeletalAnimationTrack).add_section()
            asec.set_range(0, n)
            p = asec.get_editor_property('params')
            p.set_editor_property('animation', anim)
            asec.set_editor_property('params', p)
        key_transform(ab, shot, a['id'], n)
    tick = tick_rate(seq)
    for c, act, anim in crowd:
        ab = seq.add_possessable(act)
        tr = ab.add_track(unreal.MovieSceneSkeletalAnimationTrack)
        for s0, s1, t0, rate in c['segs']:
            asec = tr.add_section()
            asec.set_range(int(s0), int(s1))
            p = asec.get_editor_property('params')
            p.set_editor_property('animation', anim)
            setp(p, 'start_frame_offset', unreal.FrameNumber(int(round(t0 * tick))))
            setp(p, 'play_rate', float(rate))
            asec.set_editor_property('params', p)
        key_transform(ab, shot, c['id'], n)
    for mv_, act in movers:
        key_transform(seq.add_possessable(act), shot, mv_['id'], n)
    for e, act in fxs:
        ab = seq.add_possessable(act)
        sec = ab.add_track(unreal.MovieScene3DTransformTrack).add_section()
        sec.set_range(0, n)
        fr_, L, R, S = [], [], [], []
        pr = [None, None, None]
        big = 1. if e['kind'] == 'chunk' else 2.     # khối cầu của Unreal bán kính 50 cm, khối của Blender bán kính 1 m
        for k, loc, q, sc in e['keys']:
            l_, r_, s_ = ue_obj({'loc': loc, 'quat': q, 'scale': sc})
            v = [unwrap(pr[0], r_.roll), unwrap(pr[1], r_.pitch), unwrap(pr[2], r_.yaw)]
            pr = v
            fr_.append(k); L.append(l_); R.append(v); S.append([x * big for x in s_])
        chans = sec.get_all_channels()
        for ch, vals in zip(chans, [[x[0] for x in L], [x[1] for x in L], [x[2] for x in L], [x[0] for x in R], [x[1] for x in R], [x[2] for x in R],
                                    [x[0] for x in S], [x[1] for x in S], [x[2] for x in S]]):
            for k, v in zip(fr_, vals):
                ch.add_key(unreal.FrameNumber(int(k)), float(v), interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)
    if fl is not None:
        ab = seq.add_possessable(fl)
        locs = [ue_loc(f[:3]) for f in shot['flash']]
        sec = ab.add_track(unreal.MovieScene3DTransformTrack).add_section()
        sec.set_range(0, n)
        add_keys(sec, [[l[0] for l in locs], [l[1] for l in locs], [l[2] for l in locs], None, None, None, None, None, None])
        lb = seq.add_possessable(fl.get_component_by_class(unreal.PointLightComponent))
        float_track(lb, 'Intensity', 'Intensity', [max(0., f[3]) * .6 for f in shot['flash']])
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
