"""Local integration for OpenWT 1.0.2. Operates on the in-memory session only."""
from hashlib import sha256

OWNER = "wop.fc"
POLICY = b"game/es/mod_wop_fc_policy_common.das"
POLICY_SHA = "f54c9165bea0d280aff90eba35c4f5e78affe4d45a6c19b5c053216c9fbd93c2"
RUNTIME = b"game/es/aimod_ground_runtime.das"
SPAWN = b"game/es/unit_spawn_and_route.das"
STOCK = {RUNTIME: "6437a373f2d447b240d51f65d873f3583449f8e3b29cfa6b39ea937510a51ce6",
         SPAWN: "b0045e7aafada146efe4bdee2ce1017d93f675524ff0fde8c6a6f0ffe6098b82"}

def integrate(table, doc):
    if OWNER not in doc.get('loaded', []):
        return
    meta = doc.get('ecsScripts', {}).get(POLICY.decode(), {})
    if meta.get("owner") != OWNER or sha256(table.get(POLICY,b'')).hexdigest() != POLICY_SHA:
        raise ValueError("WoP 火控脚本与适配器版本不符，请停用 wop.fc 或安装配套版本。")
    patched = {}
    for member, expected in STOCK.items():
        raw = table.get(member,b'')
        if sha256(raw).hexdigest() != expected:
            raise ValueError("WoP 火控不支持当前脚本版本，请停用 wop.fc：" + member.decode())
        s = raw.decode('utf-8').replace('\r\n','\n')
        def edit(anchor, result, count=1):
            nonlocal s
            if s.count(anchor) != count:
                raise ValueError("WoP 火控定位失败 " + member.decode() + " " + anchor[:50])
            s = s.replace(anchor, result)
        key = "require %appGame.es.offline_ground_laser_common"
        edit(key,key+"\nrequire %appGame.es.mod_wop_fc_policy_common")
        if member == RUNTIME:
            runtime(edit)
            vision_runtime(s,edit)
        else:
            spawn(edit)
        patched[member] = (s.replace('\n','\r\n') if b'\r\n' in raw else s).encode()
    table.update(patched)


def runtime(edit):
    edit('  lastAttackRefreshAt : float = -100.0', '''  lastAttackRefreshAt : float = -100.0
  wopMount : WopMount = WopMount()
  wopHeld : float = -1.0
  wopAimErr : float2 = float2(0.0)
  wopShake : float2 = float2(0.0)
  wopAimValid : bool = false
  wopSalt : uint = 0u
  wopBlocks : int = 0
  wopMotion : float = 0.0
  wopMotionAt : float = -100.0
  wopRollLogs : int = 0
  wopLaser : int = -1
  wopTarget : EntityId = INVALID_ENTITY_ID
  wopSince : float = -100.0
  wopLogged : bool = false''')
    # Symmetric LOS caching must include the observer's foliage setting.
    edit('struct private AimodPerceptionLos\n','struct private AimodPerceptionLos\n  trees : bool = false\n')
    edit('  if (cached.observer == lo && cached.target == hi && age',
         '''  let wopTrees = (mod_wop_fc_options(observer) & 4) != 0
  if (cached.trees == wopTrees && cached.observer == lo && cached.target == hi && age''')
    edit('  let clear = aimod_has_high_los(eye, point)',
         '  let clear = aimod_has_high_los(eye, point) && (!wopTrees || !mod_wop_fc_blocked(eye, point))')
    edit('cached = AimodPerceptionLos(observer = lo,','cached = AimodPerceptionLos(trees = wopTrees, observer = lo,')
    edit('bestGroundClearLos = as_gm(attUnit) == null || aimod_has_high_los(eyeHigh, attHigh)',
         'bestGroundClearLos = aimod_has_high_los(eyeHigh, attHigh) && ((wopFlags & 4) == 0 || !mod_wop_fc_blocked(eyeHigh, attHigh))')
    edit('    let eyeHigh = float3(unit.pos.x, max(gunPos.y + 0.6, unit.pos.y + 2.4), unit.pos.z)',
         '''    if !isAntiAir && (mod_wop_fc_options(eid) & 124) != 0
      set_unit_attack_type(unit, "hold_fire")
      return
    let eyeHigh = float3(unit.pos.x, max(gunPos.y + 0.6, unit.pos.y + 2.4), unit.pos.z)''')
    edit('  let canLookUp = now >= contact.airRetryAt',
         '''  let wopFlags = mod_wop_fc_options(eid)
  let canLookUp = (wopFlags & 1) == 0 && now >= contact.airRetryAt''')
    edit('  if openwt_ai__antiAir && as_gm(targetUnit) == null\n    if slot >= 0',
         '''  let fcFlagsWop = mod_wop_fc_options(eid)
  let fcTrees = (fcFlagsWop & 4) != 0
  if (openwt_ai__antiAir || (fcFlagsWop & 1) != 0) && as_gm(targetUnit) == null
    if !openwt_ai__antiAir
      set_unit_attack_type(unit__ref.unit, "dont_aim")
    if slot >= 0
      g_aimod_states[slot].wopTarget = INVALID_ENTITY_ID''')
    edit('let allowOmni = !openwt_ai__diagnosed3 || !openwt_ai__diagnosed2','let allowOmni = !openwt_ai__diagnosed2',2)
    edit('      g_aimod_states[slot].currentTargetEid = INVALID_ENTITY_ID\n      g_aimod_states[slot].fcFlags = 0\n      g_aimod_states[slot].fireSampleTarget = INVALID_ENTITY_ID',
         '''      g_aimod_states[slot].currentTargetEid = INVALID_ENTITY_ID
      g_aimod_states[slot].wopTarget = INVALID_ENTITY_ID
      g_aimod_states[slot].fcFlags = 0
      g_aimod_states[slot].fireSampleTarget = INVALID_ENTITY_ID''', 2)
    edit('  if !targetEid\n    g_aimod_states[slot].isExposedLongRange = false',
         '''  if !targetEid
    contact.wopHeld = -1.0
    contact.wopTarget = INVALID_ENTITY_ID
    g_aimod_states[slot].isExposedLongRange = false''')
    # Native fallback uses the same visibility clock. PID keeps a separate muzzle ray check.
    edit('  if primaryIsGround && !bestGroundClearLos && !omniscient',
         '''  var wopNativeReady = true
  var wopPenalty = 0.0
  if primaryIsGround && !openwt_ai__antiAir
    if contact.wopLaser < 0
      contact.wopLaser = mod_wop_fc_laser(unit__ref.unit) ? 1 : 0
    let factor = mod_wop_fc_factor(bestGroundDist, get_int(eid,"wop_fc__start") ?? 650, contact.wopLaser == 1)
    wopPenalty = mod_wop_fc_spread(eid, wopFlags, factor)
    let mid = primaryTarget.unitTm * primaryTarget.boundingBox.center
    let upper = mid + float3(0.0, max(0.35, primaryTarget.boundingBox.width.y * 0.28), 0.0)
    let covered = (wopFlags & 4) != 0 && mod_wop_fc_blocked(gunPos, mid)
    let sensitivity = mod_wop_fc_sensitivity(eid,wopFlags)
    let nativeLeaf = mod_wop_fc_leaf(gunPos,covered ? upper : mid,sensitivity)
    let visible = bestGroundClearLos && nativeLeaf<1.0 && (!covered || !mod_wop_fc_blocked(gunPos, upper))
    wopPenalty += nativeLeaf*0.55
    let waitTime = mod_wop_fc_wait(eid, wopFlags, bestGroundDist, factor, reactScale, contact.wopLaser == 1, covered) + 0.25*nativeLeaf
    wopNativeReady = mod_wop_fc_ready(contact.wopTarget, contact.wopSince, visible ? targetEid : INVALID_ENTITY_ID, now, waitTime)
  if primaryIsGround && !bestGroundClearLos && !omniscient''')
    edit('accuracy = aimod_hull_accuracy(strength,bestGroundDist,contact.rangefinderState == 1)',
         'accuracy = aimod_hull_accuracy(strength,bestGroundDist,(wopFlags & 2) != 0 || contact.rangefinderState == 1) * max(0.05, 1.0 - 0.65 * wopPenalty)')
    edit('  if isPreAimMode || (!openwt_ai__antiAir && (contact.reactionTarget',
         '  if !wopNativeReady || isPreAimMode || (!openwt_ai__antiAir && (contact.reactionTarget')
    # Filter the actual surface hits, including silhouette retries, before accepting a point.
    edit('''    let depth = ground_ai_surface_depth(shooter, targetId, eye, samplePoint + ray * padding)
    if depth <= 0.0''',
         '''    let depth = ground_ai_surface_depth(shooter, targetId, eye, samplePoint + ray * padding)
    if depth <= 0.0 || ((mod_wop_fc_options(shooter) & 4) != 0 && mod_wop_fc_blocked(eye, eye + ray * depth))''', 2)
    edit('  if !hasClearShot && !airContact && havePoint',
         '''  if hasClearShot && !airContact && fcTrees && mod_wop_fc_blocked(gunPos, targetCenter)
    hasClearShot = false
  let leafAtAim = hasClearShot && !airContact && !openwt_ai__antiAir ? mod_wop_fc_leaf(gunPos,targetCenter,mod_wop_fc_sensitivity(eid,fcFlagsWop)) : 0.0
  if leafAtAim>=1.0
    hasClearShot = false
    if (bot.watch.leafMask & 4)==0
      bot.watch.leafMask = bot.watch.leafMask | 4
      print("WOP_LEAF hold actor={uint(eid)} target={uint(openwt_ai__target)}\\n")
  if !hasClearShot
    bot.wopTarget = INVALID_ENTITY_ID
  if !hasClearShot && !airContact && havePoint''')
    edit('    let diffScale = bot.rangefinderState == 1 ? baseScale : baseScale * extra',
         '    let diffScale = (!openwt_ai__antiAir && (fcFlagsWop & 2) != 0) || bot.rangefinderState == 1 ? baseScale : baseScale * extra')
    edit('  var droveTurret = false\n  var fireRequested = false',
         '''  var wopReady = true
  var rollingMiss = float2(0.0)
  var rollingRisk = float2(0.0)
  var heldOk = true
  var holdMs = 0
  var aligned = false
  if !openwt_ai__antiAir && !airContact
    if bot.wopLaser < 0
      bot.wopLaser = mod_wop_fc_laser(unit__ref.unit) ? 1 : 0
    let metres = length(targetCenter - gunPos)
    let factor = mod_wop_fc_factor(metres, get_int(eid,"wop_fc__start") ?? 650, bot.wopLaser == 1)
    let penalty = mod_wop_fc_spread(eid, fcFlagsWop, factor) + 0.55*leafAtAim
    let partial = fcTrees && hasClearShot && mod_wop_fc_blocked(gunPos, targetUnit.unitTm * targetUnit.boundingBox.center)
    let waitTime = mod_wop_fc_wait(eid, fcFlagsWop, metres, factor, safeReact, bot.wopLaser == 1, partial) + 0.25*leafAtAim
    wopReady = mod_wop_fc_ready(bot.wopTarget, bot.wopSince, hasClearShot ? openwt_ai__target : INVALID_ENTITY_ID, now, waitTime)
    if (fcFlagsWop & 32768)!=0
      holdMs = get_int(eid,"wop_fc__hold") ?? 200
    if (fcFlagsWop & 16384)!=0
      wop_load_mount(unit__ref.unit,primaryTurretNo,bot.wopMount)
      if bot.wopSalt==0u
        bot.wopSalt = uint(max(0,int(now*1000.0))) | 1u
      let ownSpeed = aimod_xz_length(shooterVel)
      bot.wopMotion = mod_wop_fc_coast(bot.wopMotion,ownSpeed,now-bot.wopMotionAt)
      bot.wopMotionAt = now
      let bearing = aimod_xz_normalize(targetCenter-gunPos,hullFwd)
      let lateral = float3(-bearing.z,0.0,bearing.x)
      // Residual motion of the world-space bore relative to the unperturbed tracking solution.
      let refPoint = nativeValid ? nativeAimPoint : sightTarget
      let refDir = aimod_xz_length(refPoint-gunPos)>0.1 ? normalize(refPoint-gunPos) : bearing
      let deltaGun = gunFwd3D-refDir
      let angular = float2(dot(deltaGun,lateral),deltaGun.y)*57.29578
      if sameTarget && bot.wopAimValid && hasClearShot && length(angular)<3.0 && sampleDt>0.0
        let rate = (angular-bot.wopAimErr)/max(0.005,sampleDt)
        let mixK = min(1.0,sampleDt*7.0)
        bot.wopShake += (float2(min(12.0,abs(rate.x)),min(12.0,abs(rate.y)))-bot.wopShake)*mixK
      else
        bot.wopShake = float2(0.0)
      bot.wopAimValid = hasClearShot && length(angular)<3.0
      bot.wopAimErr = angular
      if hasClearShot && metres>250.0 && bot.wopMotion>0.0
        let kph = ownSpeed*3.6
        let tableErr = wop_curve(bot.wopMount,kph)
        rollingRisk = float2(mod_wop_fc_axis(bot.wopMount.hLimit,kph,tableErr,bot.wopShake.x),mod_wop_fc_axis(bot.wopMount.vLimit,kph,tableErr,bot.wopShake.y))
        let key = uint(eid)*0x3c6ef373u ^ uint(openwt_ai__target)*0x27d4eb2du ^ bot.aimOffsetShotSeq*0x9e3779b9u ^ bot.wopSalt
        rollingMiss = mod_wop_fc_rolling(metres,bot.wopMotion,dot(targetVel,lateral),rollingRisk,get_int(eid,"wop_fc__rolling") ?? 100,key)
        let miss = lateral*rollingMiss.x+float3(0.0,rollingMiss.y,0.0)
        if nativeValid
          nativeAimPoint += miss
        else
          sightTarget += miss
    if hasClearShot && (penalty > 0.0 || partial)
      let correction = mod_wop_fc_aim_offset(metres, muzzleVelMps, penalty, partial, uint(eid), uint(openwt_ai__target), bot.aimOffsetShotSeq, hullRight) + hullRight * (mod_wop_fc_aim_sample(uint(eid) ^ uint(openwt_ai__target) ^ bot.aimOffsetShotSeq) * min(1.5,0.0015*metres) * leafAtAim)
      if nativeValid
        nativeAimPoint += correction
      else
        sightTarget += correction
    if hasClearShot && !bot.wopLogged
      bot.wopLogged = true
      print("WOP_FC v1.3 flags={fcFlagsWop} omni={allowOmni} actor={unit__missionName} laser={bot.wopLaser} dist={metres} penalty={penalty} partial={partial} delay={waitTime} foliage={leafAtAim}\\n")
  var droveTurret = false
  var fireRequested = false''')
    key='    fireRequested = hasClearShot && gunReady && stepOut.canFireNow && (realGunErrDeg <= stepOut.fireGateDeg)'
    edit(key,key+'\n    aligned = hasClearShot && realGunErrDeg<=stepOut.fireGateDeg && bot.pid.settledTicks>0')
    key='  g_aimod_states[slot].currentTargetEid = openwt_ai__target\n  g_aimod_states[slot].needHullAimAssist = droveTurret && needHullAssist'
    edit(key,'''  if !openwt_ai__antiAir && !airContact && holdMs>0
    heldOk = mod_wop_fc_window(bot.wopHeld,droveTurret && aligned,sameTarget,sampleDt,holdMs)
    if wopReady && fireRequested && rangeReady && bot.reactionTarget==openwt_ai__target && now>=bot.reactionReadyAt && !heldOk && bot.wopBlocks<2
      bot.wopBlocks++
      print("WOP_GATE wait actor={unit__missionName} held={bot.wopHeld} ms={holdMs}\\n")
  else
    bot.wopHeld = -1.0
'''+key)
    key='      bot.fireLastShotFrame = act.curTime\n      if g_udk_peeks[slot].active'
    edit(key,'''      if bot.wopRollLogs<5 && !openwt_ai__antiAir && !airContact
        bot.wopRollLogs++
        let ownKph = aimod_xz_length(shooterVel)*3.6
        let otherKph = aimod_xz_length(targetVel)*3.6
        let rollDist = length(targetCenter-gunPos)
        print("WOP_ROLL actor={unit__missionName} era={openwt_ai__era} kph={ownKph} targetKph={otherKph} metres={rollDist} side={rollingMiss.x} up={rollingMiss.y} held={bot.wopHeld} ms={holdMs} shakeX={bot.wopShake.x} shakeY={bot.wopShake.y} riskX={rollingRisk.x} riskY={rollingRisk.y}\\n")
'''+key)
    edit('    if fireRequested && rangeReady && bot.reactionTarget',
         '    if wopReady && fireRequested && rangeReady && heldOk && bot.reactionTarget')


def spawn(edit):
    # One per-vehicle component set, initialized on every new life.
    fields = dict(flags=65535,hold=200,rolling=100,canopy=100,first=350,far=900,laser=250,cover=350,start=650,error=100,fov=100,sweep=100,scope=16,identify=100,ridgeAt=650,ridge=800,locate=550,bearing=14)
    key = '[ecs_template]\nstruct openwt_ground_clearance'
    template = '[ecs_template]\nstruct mod_wop_fc_config\n'
    template += ''.join(f'  wop_fc__{k} : int = {val}\n' for k,val in fields.items())
    edit(key, template+'\n'+key)
    key = '  if openwt_config__done\n    return\n  var sawDead = false'
    options = ''.join(f'  let fc_{k} = get_int(reqEid, "wop_fc__{k}") ?? {val}\n' for k,val in fields.items())
    edit(key, key+'\n'+options.rstrip())
    key = '        add(blk, "destroyRIByCollision", true)'
    edit(key,key+'\n      if as_gm(unit__ref.unit) != null && !openwt_config__antiAir && !unit__ref.unit.isHumanPlayer && (fc_flags & 1) != 0\n        add(blk, "targetAir", false)')
    edit('"openwt_ground_bot_physics+openwt_ground_clearance"', '"openwt_ground_bot_physics+openwt_ground_clearance+mod_wop_fc_config"')
    key = '        set(init, "ground_clear__until", 0.0)'
    edit(key,key+'\n'+''.join(f'        set(init, "wop_fc__{k}", fc_{k})\n' for k in fields)+
         '      print("WOP_SETTINGS actor={unit__missionName} flags={fc_flags} first={fc_first} far={fc_far} laser={fc_laser} cover={fc_cover} start={fc_start} error={fc_error} fov={fc_fov} sweep={fc_sweep} scope={fc_scope} identify={fc_identify} ridgeAt={fc_ridgeAt} ridge={fc_ridge} locate={fc_locate} bearing={fc_bearing} canopy={fc_canopy} rolling={fc_rolling} hold={fc_hold}\\n")')
    # 1.0.2 resolves real army and player_0. Read settings once per scan, outside the query.
    key='  let ownTeam = int(unit__ref.unit.army) > 0 ? int(unit__ref.unit.army) : team'
    edit(key,key+'\n  let wopNoAir = !openwt_ai__antiAir && (mod_wop_fc_options(unit__ref.unit.eid) & 1) != 0')
    key='    let isAir = as_gm(other.unit) == null'
    edit(key,key+'\n    if wopNoAir && !mod_wop_fc_can_target(isAir, openwt_ai__antiAir)\n      return')
    edit('&& (as_gm(foe) == null || openwt_ground_weapon_can_fire(unit,foe))',
         '&& (as_gm(foe) == null ? (mod_wop_fc_options(unit.eid) & 1) == 0 : openwt_ground_weapon_can_fire(unit,foe))')
