-- A pretend Lightroom for test_compare_export.py: one catalog, photos with Develop settings, presets. SIM's switches
-- (hidden, lost, flaky, noreset, failat, cancelat) make it go wrong the way Lightroom 16.0.1 did or could.
local function copy(t) if type(t) ~= 'table' then return t end local o = {} for k, v in pairs(t) do o[k] = copy(v) end return o end
SIM = { exports = {}, msgs = {}, write = false, t = 0 }
local function need() assert(SIM.write, 'write access needed') end
function newPhoto(name)
  local p = { name = name, s = { Clarity2012 = 33, WhiteBalance = 'Custom', CameraProfile = 'Adobe Standard', Look = { Name = 'Adobe Color' }, mine = 1 } }
  p.copies = {}; IDS = (IDS or 0) + 1; p.localIdentifier = IDS
  function p:getFormattedMetadata(k) if k == 'copyName' then return self.copyName end return self.name end
  function p:getRawMetadata(k) assert(k == 'virtualCopies'); return self.copies end
  function p:getDevelopSettings() return copy(self.s) end
  function p:applyDevelopSettings(x) need(); for k, v in pairs(x) do self.s[k] = copy(v) end end
  function p:applyDevelopPreset(x) need(); SIM.applies = (SIM.applies or 0) + 1; if SIM.module == 'develop' or SIM.lost or (SIM.flaky and SIM.applies % 2 == 1) then return end; for k, v in pairs(x.s) do self.s[k] = copy(v) end end
  return p
end
local cat = {}
function cat:getTargetPhotos() return SIM.photos end
function cat:setSelectedPhotos(p) if SIM.hidden and p.copyName then return end self.active = p end
function cat:getTargetPhoto() return self.active end
function cat:setActiveSources() if SIM.hidden == 'source' then SIM.hidden = nil end end
function cat:createVirtualCopies(n) local p = self.active; local c = newPhoto(p.name); c.s = copy(p.s); c.copyName = n; p.copies[#p.copies+1] = c; return { c } end
function cat:withWriteAccessDo(_, f) assert(not SIM.write); SIM.write = true; local ok, e = pcall(f); SIM.write = false; if not ok then error(e) end return 'executed' end
local mods = {
  LrApplication = { activeCatalog = function() return cat end, versionString = function() return 'sim' end,
    developPresetFolders = function() return { { getDevelopPresets = function() return SIM.presets end } } end },
  LrApplicationView = { switchToModule = function(m) SIM.module = m end },
  LrDevelopController = { resetAllDevelopAdjustments = function() assert(SIM.module == 'develop'); if SIM.noreset then return end
    cat.active.s = { Clarity2012 = 0, WhiteBalance = 'As Shot', CameraProfile = 'Adobe Standard', Look = { Name = '' }, Texture = 0, Dehaze = 0, PostCropVignetteAmount = 0, GrainAmount = 0, Sharpness = 40, HueAdjustmentOrange = 0, HueAdjustmentRed = 0, ToneCurvePV2012 = { 0, 0, 255, 255 } } end },
  LrDialogs = { message = function(a, b, c) table.insert(SIM.msgs, (c or '') .. ': ' .. b) end, confirm = function() SIM.asked = true return SIM.answer or 'ok' end },
  LrExportSession = function(x) return { doExportOnCurrentTask = function() local ph = x.photosToExport[1]
      local e = x.exportSettings; table.insert(SIM.exports, { name = e.LR_tokens, s = ph:getDevelopSettings() })
      if SIM.failat == #SIM.exports then error('export broke') end
      local f = io.open(e.LR_export_destinationPathPrefix .. '/' .. e.LR_tokens .. '.jpg', 'w'); f:write('x'); f:close() end } end,
  LrFileUtils = { exists = function(p) local ok, _, code = os.rename(p, p) return ok and 'file' end, delete = os.remove },
  LrPathUtils = { child = function(a, b) return a .. '/' .. b end, getStandardFilePath = function() return DESK end },
  LrProgressScope = function() return { isCanceled = function() return SIM.cancelat and #SIM.exports >= SIM.cancelat end, setCaption = function() end, setPortionComplete = function() end, done = function() end } end,
  LrTasks = { pcall = pcall, sleep = function(x) SIM.t = SIM.t + x end, startAsyncTask = function(f) f() end },
}
function import(n) return assert(mods[n], n) end
_PLUGIN = { path = PLUG }
