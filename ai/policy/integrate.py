def vision_runtime(s,edit):
    def before(anchor,text):
        edit(anchor,text.rstrip()+'\n\n'+anchor)
    def region(start,stop,repl):
        i=s.index(start)
        j=s.index(stop,i)
        edit(s[i:j],repl.rstrip()+'\n')
    before('struct AiModBotRuntime\n',WATCH_STATE)
    before('  wopLaser : int = -1','  watch : WopEyes = WopEyes()')
    before('[never_inline]\ndef private wf_pressure(',CAP_HELPER)
    region('  for i in range(g_aimod_snap_count)\n    assume ally = g_aimod_snap[i]\n    if !ally.isGround || ally.effTeam!=team || !ally.aiEnabled\n      continue\n    let j = aimod_find_slot(ally.eid)\n    if j<0\n      continue\n    assume s = g_aimod_states[j]\n    if (!!s.engagedTargetEid',
           '[never_inline]\ndef private wf_recovering(','''  var report = p
  return wop_cap_contacts(ctx.slot,team,now,ctx.myPos,p,120.0,report)>0
''')
    region('    let capHoldSq = capHoldR * capHoldR','  let effectiveNavLockout =',
           '''    var report = curCapPos
    enemyNearCap = wop_cap_contacts(slot,ctx.myEffTeam,now,ctx.myPos,curCapPos,capHoldR,report)>0''')
    region('[never_inline]\ndef private aimod_find_contested_cap_enemy(', '[never_inline]\ndef private aimod_nav_is_capturing(', '')
    region('    let myEye = ctx.myPos + float3(0.0, 2.0, 0.0)\n    for sIdx in range(g_aimod_snap_count)\n      let cEid', '    let recentDeaths = aimod_count_recent_ally_deaths_near(capCenter',
           '''    var report = capCenter
    enemyNearCapCount = wop_cap_contacts(slot,ctx.myEffTeam,now,ctx.myPos,capCenter,220.0,report)
    for sIdx in range(g_aimod_snap_count)
      assume friendly = g_aimod_snap[sIdx]
      if friendly.eid!=ctx.eid && friendly.isGround && friendly.effTeam==ctx.myEffTeam && aimod_xz_dist_sq(friendly.pos,capCenter)<=48400.0
        allySupportCount++''')
    edit('elif aimod_find_contested_cap_enemy(ctx.myPos, ctx.myEffTeam, capCenter, capRadius, 18.0, contestedPos)\n      ctx.destination = contestedPos',
         '''elif wop_cap_contacts(slot,ctx.myEffTeam,now,ctx.myPos,capCenter,capRadius+18.0,contestedPos)>0
      // The objective stays inside the circle, with a formation offset toward the reported sector.
      let sector = aimod_xz_normalize(contestedPos-capCenter,ctx.myFwd)
      let reportedSector = capCenter + aimod_rotate_xz(sector,ctx.sideSign*0.23)*max(2.0,capRadius*0.55)
      ctx.destination = aimod_dest_within_combat_envelope(unit, ctx, caps, reportedSector) ? reportedSector : capCenter''')
    # No native hit/near-miss target shortcut for a searching observer.
    edit('  let attackerIsGround = as_gm(attackerUnit) != null',
         '''  if (mod_wop_fc_options(eid) & 128)!=0
    return
  let attackerIsGround = as_gm(attackerUnit) != null''')
    # Keep 1.0.2's native SPAA near-miss alert, including provoked ground self-defence.
    before('                     var openwt_ai__attacker : EntityId&;\n                     var openwt_ai__alertTime : float&;\n                     var openwt_ai__think : float&)',
           '                     openwt_ai__antiAir : bool = false;')
    edit('      if !fightingCloser\n        openwt_ai__attacker = evt.offender_eid',
         '''      if !openwt_ai__antiAir && bSlot>=0 && (mod_wop_fc_options(eid) & 128)!=0
        if !fightingCloser
          g_aimod_states[bSlot].lastDamageAt = now
          g_aimod_states[bSlot].lastDamageAttackerPos = shooterUnit.pos
          openwt_ai__think = 0.0
        return
      if !fightingCloser
        openwt_ai__attacker = evt.offender_eid''')
    before('[never_inline]\ndef private aimod_ground_perception_tick(',STABILIZER+'\n'+OBSERVE)
    before('  var radioTargets : uint[8]','''  let wopHuman = !openwt_ai__antiAir && !omniscient && (wopFlags & 128)!=0
  var wopBest = WopCandidate()
  let wopEye = float3(myPos.x,clamp(gunPos.y+0.40,myPos.y+1.35,myPos.y+2.45),myPos.z)
  if wopHuman
    wop_observe(slot,eid,myEffTeam,wopFlags,strength,now,safeAware,aimod_xz_length(unit__ref.unit.vel),shotHearing,radioRange,wopEye,hullFwd,turretFwd)''')
    edit('    if radioCount >= 8','    if wopHuman || radioCount >= 8')
    before('    let hasShotAudio = !isAir && aimod_acoustic_query_offender(','''    if wopHuman && !isAir
      wop_candidate(slot,eid,otherEid,now,dist,otherSpdXZ,recentShotAge,crewK,vision,wopEye,otherPos,wopFlags,wopBest)
      continue
    if !isAir && !openwt_ai__antiAir && !omniscient && (wopFlags & 8192)!=0
      if mod_wop_fc_leaf(wopEye,targetEye,mod_wop_fc_sensitivity(eid,wopFlags))>=1.0
        continue''')
    edit('  // Defensive retaliation fallback: if freshly hit while snapshot was initializing, NEVER drop live attacker target!\n  if !targetEid && openwt_ai__alertTime > 0.0',
         '''  if wopHuman && wop_identified(slot,eid,now,safeAware,wopFlags,strength,wopBest)
    targetEid = wopBest.eid
    bestGroundDist = wopBest.distance
    closestVisibleGroundDist = wopBest.distance
    bestGroundClearLos = true
    bestGroundInfoMask = 1
    contact.lastVisualTargetEid = targetEid
    contact.lastVisualTargetAt = now
    contact.lastVisualTargetPos = wopBest.point
  if !wopHuman && !targetEid && openwt_ai__alertTime > 0.0''')
    before('  // Never pass an aircraft as a secondary native target on a ground engagement.',"""  if !wopHuman && !openwt_ai__antiAir && !omniscient && !!targetEid && (wopFlags & 8192)!=0
    let fallbackTarget = get_unit_by_eid(targetEid)
    if fallbackTarget!=null && as_gm(fallbackTarget)!=null && mod_wop_fc_leaf(wopEye,fallbackTarget.unitTm * fallbackTarget.boundingBox.center,mod_wop_fc_sensitivity(eid,wopFlags))>=1.0
      targetEid = INVALID_ENTITY_ID
      bestGroundClearLos = false""")
    before('  if bestGroundClearLos && !openwt_ai__antiAir\n    g_aimod_states[slot].engagedTargetEid = targetEid','''  if primaryIsGround && bestGroundClearLos && !openwt_ai__antiAir && (bestGroundInfoMask & 1)!=0
    contact.watch.reportAt = now
    contact.watch.reportPoint = wopHuman ? wopBest.point : primaryTarget.pos
    contact.watch.reportTarget = targetEid
    contact.watch.reportTeam = myEffTeam''')
    # Keep the barrel out of the search loop. A static map watch remains possible when parked.
    edit('        aimod_apply_idle_phase2_preaim(unit__ref.unit, slot, act.dt, myEffTeam, turretScale)',
         '''        assume viewer = g_aimod_states[slot].watch
        if (mod_wop_fc_options(eid) & 128)==0 || (!viewer.focus && viewer.cueUntil<viewer.tick && aimod_xz_length(unit__ref.unit.vel)<1.4)
          aimod_apply_idle_phase2_preaim(unit__ref.unit, slot, act.dt, myEffTeam, turretScale)''')
    before('  if !aimod_fire_sample_due(slot, openwt_ai__target, act.curTime)','''  if !openwt_ai__antiAir && (fcFlagsWop & 128)!=0 && !(openwt_ai__difficulty==3 && allowOmni) && as_gm(targetUnit)!=null
    if slot<0 || !g_aimod_states[slot].watch.confirmed || g_aimod_states[slot].watch.focus!=openwt_ai__target
      if slot>=0
        g_aimod_states[slot].wopHeld = -1.0
      set_unit_attack_type(unit__ref.unit, "dont_aim")
      return''')

    # Holding a neutral circle is a separate decision from the approach.
    edit('  let contestedSq = (capR + 15.0) * (capR + 15.0)',
         '''  var capReport = capCenter
  if wop_cap_contacts(ctx.slot,ctx.myEffTeam,ctx.now,ctx.myPos,capCenter,capR+15.0,capReport)>0
    return false''')
    edit('''    let sPos = g_aimod_snap[sIdx].pos
    if sEff != ctx.myEffTeam
      if aimod_xz_dist_sq(sPos, capCenter) <= contestedSq
        return false
    elif g_aimod_snap[sIdx].eid != ctx.eid''',
         '''    if sEff != ctx.myEffTeam
      continue
    let sPos = g_aimod_snap[sIdx].pos
    if g_aimod_snap[sIdx].eid != ctx.eid''')
