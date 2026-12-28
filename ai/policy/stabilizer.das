// Read the actual primary mount (trigger + ordinal), not an arbitrary MG.
[never_inline]
def private wop_read_mount(model : DataBlock const&; trigger, ordinal : int; var cfg : WopMount&) : bool
  let weapons = datablock_get_block_by_name(model,"commonWeapons")
  if weapons==null
    return false
  var index = 0
  var found = false
  var info = WopMount()
  datablock_for_each_block(*weapons,"Weapon") <| $(entry)
    if get_trigger_no_by_name(datablock_getStr(entry,"trigger",""))==trigger
      if index==ordinal
        found = true
        let stab = datablock_get_block_by_name(entry,"gunStabilizer")
        if stab!=null
          if datablock_getBool(*stab,"hasHorizontal",false)
            info.hLimit = datablock_getReal(*stab,"horizontalSpeedLimitKPH",0.0)
          if datablock_getBool(*stab,"hasVertical",false)
            info.vLimit = datablock_getReal(*stab,"verticalSpeedLimitKPH",0.0)
          let errors = datablock_get_block_by_name(*stab,"errorKPHToDegrees")
          if errors!=null
            for i in range(errors.paramCount)
              if info.count<5 && datablock_get_param_name(*errors,uint(i))=="row"
                info.curve[info.count] = datablock_getPoint2(*errors,i)
                info.count++
      index++
  if found
    cfg = info
  return found

[never_inline]
def private wop_load_mount(unit : Unit const?; turretNo : int; var cfg : WopMount&)
  if unit==null || unit.weap==null || cfg.turretNo==turretNo
    return
  var group = -1
  var ordinal = -1
  for i, turret in iter_range(unit.weap.turret), unit.weap.turret
    if i==turretNo
      group = int(turret.triggerNo)
      ordinal = int(turret.weaponIndex)
      break
  cfg = WopMount()
  let cls = get_string(unit.eid,"unit__className","")
  var found = group>=0 && unit.modBlk!=null && wop_read_mount(*unit.modBlk,group,ordinal,cfg)
  if !found && group>=0 && starts_with(to_lower(cls),"tankmodels/") && find(cls,"..")<0
    using() <| $(var model : DataBlock)
      if datablock_load(model,"gamedata/units/{cls}.blk", DataBlockReadFlag.ROBUST)
        found = wop_read_mount(model,group,ordinal,cfg)
  cfg.turretNo = turretNo
  print("WOP_MOUNT unit={cls} turret={turretNo} trigger={group} index={ordinal} found={found} horizontal={cfg.hLimit} vertical={cfg.vLimit} rows={cfg.count}\n")

[never_inline]
def private wop_curve(cfg : WopMount const&; kph : float) : float
  var last = float2(0.0)
  for i in range(cfg.count)
    let p = cfg.curve[i]
    if kph<=p.x
      return last.y + (p.y-last.y)*clamp((kph-last.x)/max(0.01,p.x-last.x),0.0,1.0)
    last = p
  return last.y

