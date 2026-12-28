GUI_STOCK={
 b'gui/offline/settings.tpl': 'e07f2d62939bebfa7d5b80ec2da80fcf2a6ac80a18ac116167f4fdbd9f29f09d',
 b'scripts/offline/settings.nut':'a9d24f7d537065cbbfdeb341614bf8997093a32befc2985a7943fdf7c4c60b0f',
 b'scripts/offline/optionswindow.nut':'ac603876e412d7580d9d70fd8c653c463120219b028d0a4ad665af6fa5f7cae4',
 b'scripts/offline/aidirector.nut':'7c62c7f32ce056f8b5ed27a2e5ae3f7c3719ad4674a4779e5c13a25d60d2643b'}
PREF_PATH=b'scripts/offline/wopfc.nut'
PREFS='''from "%appGlobals/clientState/localProfile.nut" import loadLocalAccountSettings, saveLocalAccountSettings
let switches = { blockAir=1, ranging=2, trees=4, firstOn=8, farOn=16, laserOn=32, coverOn=64, humanView=128, sweepOn=256, scopeOn=512, ridgeOn=1024, bearingOn=2048, cuesOn=4096, canopyOn=8192, rollingOn=16384, holdOn=32768 }
let bounds = { first=[0,1200,350], far=[0,2500,900], laser=[0,1500,250], cover=[0,1500,350], start=[300,1500,650], error=[10,150,100], fov=[60,130,100], sweep=[25,150,100], scope=[10,30,16], identify=[30,200,100], ridgeAt=[300,1600,650], ridge=[0,3000,800], locate=[0,2000,550], bearing=[5,35,14], canopy=[50,200,100], rolling=[25,200,100], hold=[50,500,200] }
function checked(key, value) {
  let b = bounds[key]
  if (typeof value != "integer")
    return b[2]
  return value < b[0] ? b[0] : value > b[1] ? b[1] : value
}
function make(src = null) {
  let out = {}
  foreach (key, _bit in switches)
    out[key] <- src?[key] != false
  foreach (key, b in bounds)
    out[key] <- checked(key, src?[key] ?? b[2])
  return out
}
function load(side) {
  let data = make()
  foreach (key, fallback in data)
    data[key] = loadLocalAccountSettings($"wopFireControlV11/{side}/{key}", fallback)
  return make(data)
}
function save(side, data) {
  foreach (key, value in make(data))
    saveLocalAccountSettings($"wopFireControlV11/{side}/{key}", value)
}
function mask(data) {
  local flags = 0
  foreach (key, bit in switches)
    if (data[key])
      flags += bit
  return flags
}
return { switches, bounds, make, load, save, mask, checked }
'''
IMPORT='let wopFc = require("%scripts/offline/wopfc.nut")\n'
def ui_template(s,edit):
    section=s[s.index('  <<#groundAi>>\n'):s.index("      tdiv { id:t='offline_gai_section_tiers'")]
    cap=section[section.rindex("      tdiv { width:t='0.326pw'"):section.rindex("      }\n    }")+8]
    assert 'offline_gai_tab_caps' in cap
    tab=cap.replace('_caps','_fire').replace('兵种数量上限','拟真火控')
    sight=cap.replace('_caps','_sight').replace('兵种数量上限','观察与识别')
    edit(section,section.replace(cap,tab+sight+cap).replace('0.326pw','0.192pw').replace('强度微调（%）','强度微调'))
    edit('噩梦档全图警觉','噩梦全知')
    edit('开启（默认：仅噩梦档启用强警觉）','开启（仅噩梦档，仍受射界限制）')
    edit('关闭（噩梦档仅使用常规索敌与电台）','关闭（默认，按视野和情报索敌）')
    edit('调低（如 50%）开火更快，调高（如 200%）反应更慢；同时影响远距测距等待时间。','越低反应越快。该倍率也作用于拟真火控的瞄准时间。')
    def combo(key):
        return """ComboBox { id:t='offline_gai_fc_KEY'; width:t='0.15pw'; on_select:t='onOfflineGaiFire'
          option { optiontext { text:t='关闭' } }
          option { optiontext { text:t='开启' } }
        }""".replace('KEY',key)
    def row(title,flag='',value='',lo=0,hi=0,step=50,default=0,note=''):
        toggle=combo(flag) if flag else "tdiv { width:t='0.15pw'; height:t='ph' }"
        if value:
            tail=f"""tdiv {{ width:t='0.40pw'; margin-left:t='0.025pw'; height:t='ph'
          slider {{ id:t='offline_gai_fc_{value}'; width:t='pw'; height:t='ph'; min:t='{lo}'; max:t='{hi}'; step:t='{step}'; value:t='{default}'
            on_change_value:t='onOfflineGaiFire'; focus_border{{}} tdiv{{}}
          }}
        }}
        activeText {{ id:t='offline_gai_fc_{value}_text'; width:t='0.15pw'; margin-left:t='0.02pw'; text:t='' }}"""
        else:
            tail=f"textareaNoTab {{ width:t='0.54pw'; margin-left:t='0.025pw'; text:t='{note}' }}"
        return """      tdiv { width:t='pw'; height:t='1@buttonHeight'; margin-top:t='@blockInterval'; flow:t='horizontal'
        textareaNoTab { width:t='0.245pw'; text:t='TITLE' }
        SWITCH
        TAIL
      }
""".replace('TITLE',title).replace('SWITCH',toggle).replace('TAIL',tail)
    fire="""      tdiv { id:t='offline_gai_section_fire'; width:t='pw'; flow:t='vertical'; display:t='hide'
      tdiv { width:t='pw'; height:t='1@buttonHeight'; flow:t='horizontal'
        activeText { text:t='本火控的调教方向为偏向玩家真实游玩的体验'; caption:t='yes'; width:t='0.74pw' }
        Button_text { width:t='0.25pw'; text:t='套用真人混编'; _on_click:t='onOfflineGaiHuman'; background-color:t='#35617B' }
      }
"""
    fire+=row('普通车禁止对空','blockAir',note='关闭后恢复原版近距离对空。防空车不受影响。')
    fire+=row('树木碰撞判定','trees',note='检查树干等实体碰撞，树冠遮挡单独设置。')
    fire+=row('树冠遮挡敏感度','canopyOn','canopy',50,200,5,100)
    fire+=row('行进间远射误差','rollingOn','rolling',25,200,5,100)
    fire+=row('无激光测距误差','ranging','error',10,150,5,100)
    fire+=row('误差起始距离','','start',300,1500,50,650)
    fire+="""      tdiv { width:t='pw'; height:t='1@dp'; margin-top:t='@blockInterval'; background-color:t='#35495A' }
      activeText { text:t='瞄准时间（反应倍率为 100% 时）'; caption:t='yes'; margin-top:t='@blockInterval' }
"""
    fire+=row('连续对准时间','holdOn','hold',50,500,25,200)
    fire+=row('接敌最低瞄准时间','firstOn','first',0,1200,50,350)
    fire+=row('远射 · 无激光','farOn','far',0,2500,50,900)
    fire+=row('远射 · 有激光','laserOn','laser',0,1500,50,250)
    fire+=row('部分遮挡追加时间','coverOn','cover',0,1500,50,350)
    fire+="""      textareaNoTab { id:t='offline_gai_fc_note'; width:t='pw'; text:t=''; margin-top:t='@blockInterval' }
      textareaNoTab { width:t='pw'; text:t='炮口偏离、遮挡或换目标会重计连续对准时间。行进间远射误差越大，碰巧无额外偏差的概率越低。'; margin-top:t='@blockInterval' }
      }
"""
    key="      tdiv { id:t='offline_gai_section_caps'"
    sight="""      tdiv { id:t='offline_gai_section_sight'; width:t='pw'; flow:t='vertical'; display:t='hide'
      activeText { caption:t='yes'; text:t='观察方向与扫视'; margin-top:t='@blockInterval' }
"""
    sight+=row('拟真观察 · 视野','humanView','fov',60,130,5,100)
    sight+=row('侧向扫视占比','sweepOn','sweep',25,150,5,100)
    sight+=row('远距离观察视角','scopeOn','scope',10,30,2,16)
    sight+=row('听声与友军报点','cuesOn','bearing',5,35,1,14)
    sight+="""      textareaNoTab { width:t='pw'; text:t='行进时优先看路。听声和报点只提供大致方向，右侧角度是最大方向偏差。视角越窄，观察范围越小。'; margin-top:t='@blockInterval' }
      activeText { caption:t='yes'; text:t='目标辨认与炮声定位'; margin-top:t='2@blockInterval' }
"""
    sight+=row('基础辨认时间','','identify',30,200,5,100)
    sight+=row('未开火露头追加','ridgeOn','ridge',0,3000,50,800)
    sight+=row('露头加时起点','','ridgeAt',300,1600,50,650)
    sight+=row('开火后判断来向','bearingOn','locate',0,2000,50,550)
    sight+="""      textareaNoTab { id:t='offline_gai_fc_hint'; width:t='pw'; text:t=''; margin-top:t='@blockInterval' }
      textareaNoTab { width:t='pw'; text:t='辨认后才转炮。追加时间随距离调整，已锁定的目标连续射击不会重置。关闭拟真观察可恢复旧索敌，据点情报修复始终保留。'; margin-top:t='@blockInterval' }
      }
"""
    edit(key,fire+'\n'+sight+'\n'+key)

def settings(s,edit):
    key='let profileStore = require("%scripts/offline/profile.nut")'
    edit(key,IMPORT+key)
    edit('nightmareOmniscient = src?.nightmareOmniscient != false','nightmareOmniscient = src?.nightmareOmniscient == true\n    fire = wopFc.make(src?.fire)')
    edit('    return { independentSides = indep, enemy, ally }','''    enemy.fire = wopFc.load("enemy")
    ally.fire = indep ? wopFc.load("ally") : wopFc.make(enemy.fire)
    return { independentSides = indep, enemy, ally }''')
    edit('["tiers", "tuning", "caps"]','["tiers", "tuning", "fire", "sight", "caps"]')
    edit('function refreshGaiPreviews(handler) {','''function refreshWop(handler, side) {
  let f = side.fire
  let enabled = {hold=f.holdOn, rolling=f.rollingOn, canopy=f.canopyOn, first=f.firstOn, far=f.farOn, laser=f.laserOn, cover=f.coverOn && f.trees, error=f.ranging, start=f.ranging || f.farOn,
    fov=f.humanView, sweep=f.humanView && f.sweepOn, scope=f.humanView && f.scopeOn, identify=f.humanView, ridge=f.humanView && f.ridgeOn,
    ridgeAt=f.humanView && f.ridgeOn, locate=f.humanView && f.bearingOn, bearing=f.humanView && f.cuesOn}
  foreach (key in ["sweepOn","scopeOn","ridgeOn","bearingOn","cuesOn"]) {
    let toggle = handler.scene.findObject($"offline_gai_fc_{key}")
    if (checkObj(toggle))
      toggle.enable(f.humanView)
  }
  gaiSetText(handler, "offline_gai_fc_hint", !f.humanView ? "当前使用旧版索敌。" : side.nightmareOmniscient ? "噩梦全知已开启，噩梦车辆跳过拟真观察。可在强度微调中关闭。" : "单一观察视角已启用。提高辨认时间倍率会延后锁敌。")
  foreach (key, _b in wopFc.bounds) {
    let obj = handler.scene.findObject($"offline_gai_fc_{key}")
    if (checkObj(obj))
      obj.enable(enabled[key])
    let val = f[key]
    let text = ["start","ridgeAt"].contains(key) ? $"{val} 米" : ["error","sweep","identify","canopy","rolling"].contains(key) ? $"{val}%" : ["scope","fov","bearing"].contains(key) ? $"{val}°" : $"{val} 毫秒"
    gaiSetText(handler, $"offline_gai_fc_{key}_text", enabled[key] ? text : "未启用")
  }
  let cover = handler.scene.findObject("offline_gai_fc_coverOn")
  if (checkObj(cover))
    cover.enable(f.trees)
  let first = f.firstOn ? f.first : 0
  let far = f.farOn ? f.far : 0
  let laser = f.laserOn ? f.laser : 0
  let a = ((first > far ? first : far) * side.reactionPct + 50) / 100
  let b = ((first > laser ? first : laser) * side.reactionPct + 50) / 100
  gaiSetText(handler, "offline_gai_fc_note", $"反应倍率 {side.reactionPct}%   ·   远射上限（无遮挡）  无激光 {a} 毫秒   /   有激光 {b} 毫秒")
}

function refreshGaiPreviews(handler) {''')
    edit('  gaiSetText(handler, "offline_gai_reactionPct_text",','  refreshWop(handler, side)\n  gaiSetText(handler, "offline_gai_reactionPct_text",')
    edit('  syncGaiTabUi(handler)\n  refreshGaiPreviews(handler)','''  foreach (key, _bit in wopFc.switches) {
    let obj = handler.scene.findObject($"offline_gai_fc_{key}")
    if (checkObj(obj))
      obj.setValue(side.fire[key] ? 1 : 0)
  }
  foreach (key, _b in wopFc.bounds) {
    let obj = handler.scene.findObject($"offline_gai_fc_{key}")
    if (checkObj(obj))
      obj.setValue(side.fire[key])
  }
  syncGaiTabUi(handler)
  refreshGaiPreviews(handler)''')
    edit('function onGaiCapChange(handler) {','''function onGaiFire(handler) {
  if (!handler.isValid() || !checkObj(handler.scene) || handler.isFillingSettings)
    return
  let side = gaiCurrentSide(handler)
  if (side == null) return
  foreach (key, _bit in wopFc.switches) {
    let obj = handler.scene.findObject($"offline_gai_fc_{key}")
    if (checkObj(obj))
      side.fire[key] = obj.getValue() == 1
  }
  foreach (key, _b in wopFc.bounds) {
    let obj = handler.scene.findObject($"offline_gai_fc_{key}")
    if (checkObj(obj))
      side.fire[key] = wopFc.checked(key, obj.getValue().tointeger())
  }
  if (!handler.groundAiDraft.independentSides)
    handler.groundAiDraft.ally = cloneSideConfig(side)
  refreshWop(handler, side)
  gaiSetText(handler, "offline_gai_status", "已修改，保存后下一场生效")
}
function onGaiHuman(handler) {
  if (!handler.isValid() || !checkObj(handler.scene) || handler.isFillingSettings)
    return
  let side = gaiCurrentSide(handler)
  if (side == null) return
  side.preset = "custom"
  side.weights = {basic=0, standard=55, hard=40, nightmare=5}
  side.reactionPct = 115
  side.accuracyPct = 95
  side.turretPct = 100
  side.awarenessPct = 95
  side.nightmareOmniscient = false
  side.fire = wopFc.make()
  if (!handler.groundAiDraft.independentSides)
    handler.groundAiDraft.ally = cloneSideConfig(side)
  syncGaiControls(handler)
  gaiSetText(handler, "offline_gai_status", "标准 55% / 困难 40% / 噩梦 5%，全知关。待保存")
}
function onGaiCapChange(handler) {''')
    edit('  resetGroundAi, saveGroundAi,','  resetGroundAi, saveGroundAi, onGaiFire, onGaiHuman,')
    key='  let ally = draft.independentSides ? cloneSideConfig(draft.ally) : cloneSideConfig(enemy)'
    edit(key,key+'''
  let fireEnemy = enemy.fire
  let fireAlly = ally.fire
  enemy.$rawdelete("fire")
  ally.$rawdelete("fire")''')
    key='  gaiSetText(handler, "offline_gai_status", "正在保存…")\n  profileStore.applyCommand("set_options", payload, function(success, result) {'
    edit(key,key+'''
    if (success) {
      wopFc.save("enemy", fireEnemy)
      wopFc.save("ally", fireAlly)
    }''')

def window(s,edit):
    key='  onOfflineGaiTab_caps = @() settings.selectGaiTab(this, "caps")'
    edit(key,key+'''
  onOfflineGaiTab_fire = @() settings.selectGaiTab(this, "fire")
  onOfflineGaiTab_sight = @() settings.selectGaiTab(this, "sight")
  onOfflineGaiFire = @() settings.onGaiFire(this)
  onOfflineGaiHuman = @() settings.onGaiHuman(this)''')

def director(s,edit):
    key='let profile = require("%scripts/offline/profile.nut")'
    edit(key,IMPORT+key)
    key='    let tuning = active.modeRules?.groundAiTuning?[sideKey]'
    edit(key,key+'''
    let prefs = profile.getProfile()?.options.groundAiConfig
    let selectedSide = prefs?.independentSides == true ? sideKey : "enemy"
    let wopOmni = prefs?[selectedSide].nightmareOmniscient == true && tuning?.nightmareOmniscient != false''')
    edit('comp.openwt_ai__diagnosed2 = !(tuning?.nightmareOmniscient ?? true)','comp.openwt_ai__diagnosed2 = !wopOmni')
    edit('comp.openwt_ai__diagnosed2 = false','comp.openwt_ai__diagnosed2 = !wopOmni')
    edit('      g_entity_mgr.createEntity("openwt_ai_config_request", {','''      let fc = wopFc.load(selectedSide)
      g_entity_mgr.createEntity("openwt_ai_config_request+mod_wop_fc_config", {
        wop_fc__flags = wopFc.mask(fc), wop_fc__canopy = fc.canopy, wop_fc__rolling = fc.rolling, wop_fc__hold = fc.hold, wop_fc__first = fc.first,
        wop_fc__fov = fc.fov, wop_fc__sweep = fc.sweep, wop_fc__scope = fc.scope,
        wop_fc__identify = fc.identify, wop_fc__ridgeAt = fc.ridgeAt, wop_fc__ridge = fc.ridge,
        wop_fc__locate = fc.locate, wop_fc__bearing = fc.bearing,
        wop_fc__far = fc.far, wop_fc__laser = fc.laser,
        wop_fc__cover = fc.cover, wop_fc__start = fc.start, wop_fc__error = fc.error,''')

def integrate_gui(table,doc):
    if OWNER not in doc.get('loaded',[]): return
    if PREF_PATH in table: raise ValueError('WoP 火控设置文件冲突')
    changes={PREF_PATH:PREFS.encode()}
    for member,patch in zip(GUI_STOCK,(ui_template,settings,window,director)):
        raw=table.get(member,b'')
        if sha256(raw).hexdigest()!=GUI_STOCK[member]:
            raise ValueError("请先停用 wop.fc，界面脚本版本或其他模组不兼容 "+member.decode())
        s=raw.decode('utf8').replace('\r\n','\n')
        def edit(key,repl):
            nonlocal s
            if s.count(key)!=1:raise ValueError((member,key,s.count(key)))
            s=s.replace(key,repl)
        patch(s,edit)
        changes[member]=(s.replace('\n','\r\n') if b'\r\n' in raw else s).encode()
    table.update(changes)

