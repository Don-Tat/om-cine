-- The work is done on a virtual copy, so the photo's own edit stays as it is. For each export the copy is reset in
-- Develop, gets one preset and perhaps some settings in Library, is read back, then exported as NAME.jpg.
-- Found in Lightroom 16.0.1: a change made from here while Develop is open can get lost, and applyDevelopSnapshot did
-- nothing in Library. So only the reset runs in Develop, and there are no snapshots.
local LrApplication = import 'LrApplication'
local LrApplicationView = import 'LrApplicationView'
local LrDevelopController = import 'LrDevelopController'
local LrDialogs = import 'LrDialogs'
local LrExportSession = import 'LrExportSession'
local LrFileUtils = import 'LrFileUtils'
local LrPathUtils = import 'LrPathUtils'
local LrProgressScope = import 'LrProgressScope'
local LrTasks = import 'LrTasks'

local Core = {}

local TITLE = 'Caduceus comparison export'
local FOLDER = 'caduceus-lr-test'                       -- on the desktop: the exports and the log
local LOG = 'lightroom-log.txt'
local WANTED = { target = 'CC170205' }                  -- the photo a menu line is meant for
local COPY_NAME = 'Caduceus test'
local MARK_KEY, MARK_VALUE = 'Clarity2012', 7           -- set before Reset: gone when Reset is done
local WAIT, TRIES = 0.2, 50                             -- seconds between reads, reads before giving up
local HOLD = 1                                          -- seconds the settings have to stay right before the export
local ATTEMPTS = 3                                      -- times a step is applied before it counts as wrong
local CURVES = { 'ToneCurvePV2012', 'ToneCurvePV2012Red', 'ToneCurvePV2012Green', 'ToneCurvePV2012Blue' }

local NATURAL, STANDARD = 'Camera Natural', 'Adobe Standard'
local function slider(name) return { preset = name .. ' SLIDERS', camera = NATURAL, look = '' } end
local function profile(name) return { preset = 'Apply ' .. name, camera = STANDARD, look = name } end
local NO_FILM = slider('No film')
local NO_FILM_STANDARD = { preset = 'No film STANDARD', camera = STANDARD, look = '' }
local FILMS = { 'Portra 160', 'Gold 200', 'Velvia 50', 'Portra 400' }   -- as webapp/scripts/looklab.mjs

local function step(file, how, settings)
  return { file = file, preset = how.preset, camera = how.camera, look = how.look, settings = settings }
end

local STEPS = {
  target = {
    step('nofilm', NO_FILM),
    step('nofilm-adobestandard', NO_FILM_STANDARD),
    step('nofilm-profile', profile('No film PROFILE')),
    step('adobecolor', profile('Adobe Color')),
  },
  photos = {
    step('nofilm', NO_FILM),
    step('nofilm-adobestandard', NO_FILM_STANDARD),
    step('portra400-profile', profile('Portra 400 PROFILE')),
    step('velvia50-profile', profile('Velvia 50 PROFILE')),
  },
  effects = { step('base', NO_FILM) },
}
for _, film in ipairs(FILMS) do
  local file = film:lower():gsub(' ', '')
  table.insert(STEPS.target, step(file .. '-preset', slider(film)))
  table.insert(STEPS.target, step(file .. '-profile', profile(film .. ' PROFILE')))
end

-- Effects: one Lightroom slider at a time on the photo without a film
local function sweep(name, key, values, also)
  for _, v in ipairs(values) do
    local settings = { [key] = v }
    for k, x in pairs(also or {}) do settings[k] = x end
    table.insert(STEPS.effects, step(string.format('%s%+d', name, v), NO_FILM, settings))
  end
end
sweep('clarity', 'Clarity2012', { -100, -70, -40, -20, 20, 40, 70, 100 })
sweep('texture', 'Texture', { -100, -50, 50, 100 })
sweep('dehaze', 'Dehaze', { -40, -20, 20, 40 })
sweep('vignette', 'PostCropVignetteAmount', { -60, -40, -20, 20, 40, 60 },
  { PostCropVignetteStyle = 1, PostCropVignetteMidpoint = 50, PostCropVignetteFeather = 50 })
sweep('vignette-midpoint', 'PostCropVignetteMidpoint', { 0, 25, 75 },
  { PostCropVignetteStyle = 1, PostCropVignetteAmount = -40, PostCropVignetteFeather = 50 })
sweep('grain', 'GrainAmount', { 15, 30, 50, 75 }, { GrainSize = 25, GrainFrequency = 50 })
sweep('grain-size', 'GrainSize', { 10, 50 }, { GrainAmount = 50, GrainFrequency = 50 })
sweep('sharpness', 'Sharpness', { 0, 20, 70, 110 })
Core.STEPS = STEPS

local EFFECT_KEYS = {}                                  -- every slider the effects use
for _, s in ipairs(STEPS.effects) do for k in pairs(s.settings or {}) do EFFECT_KEYS[k] = true end end

local MAX_PHOTOS = { target = 1, photos = 5, effects = 1 }

local function waitFor(test)
  for _ = 1, TRIES do
    if test() then return true end
    LrTasks.sleep(WAIT)
  end
  return false
end

local function write(catalog, what, fn)
  local done = catalog:withWriteAccessDo(what, fn, { timeout = 30 })
  if done == 'aborted' then error('Lightroom was busy: ' .. what) end
end

-- Names end in the number of their set ("#20261217140000"), from webapp/scripts/looklab.mjs: the newest set counts
local function presetsByName()
  local found, sets = {}, {}
  for _, folder in ipairs(LrApplication.developPresetFolders()) do
    for _, preset in ipairs(folder:getDevelopPresets()) do
      local name, set = preset:getName():match('^(.*)( #%d+)$')
      name, set = name or preset:getName(), set or ''
      if not found[name] or set > sets[name] then found[name], sets[name] = preset, set end
    end
  end
  return found, sets
end

local function missingPresets(steps, found)
  local seen, missing = {}, {}
  for _, s in ipairs(steps) do
    if not found[s.preset] and not seen[s.preset] then missing[#missing + 1] = s.preset end
    seen[s.preset] = true
  end
  return missing
end

-- The photo's virtual copy for the tests: the one of an earlier run, or a new one
local function workingCopy(catalog, photo)
  if photo:getFormattedMetadata('copyName') == COPY_NAME then return photo end
  for _, copy in ipairs(photo:getRawMetadata('virtualCopies') or {}) do
    if copy:getFormattedMetadata('copyName') == COPY_NAME then return copy end
  end
  catalog:setSelectedPhotos(photo, { photo })
  local copies = catalog:createVirtualCopies(COPY_NAME)
  return copies and copies[1] or error('Lightroom made no virtual copy')
end

-- Reset acts on the photo that is active, so nothing happens unless that is ours
local function isActive(catalog, photo)
  local now = catalog:getTargetPhoto()
  return now ~= nil and now.localIdentifier == photo.localIdentifier
end

local function activate(catalog, photo)
  local function active() return isActive(catalog, photo) end
  catalog:setSelectedPhotos(photo, { photo })
  if waitFor(active) then return end
  catalog:setActiveSources({ catalog.kAllPhotos })
  LrTasks.sleep(HOLD)
  catalog:setSelectedPhotos(photo, { photo })
  if not waitFor(active) then error('The virtual copy is hidden: turn the Library filter off and try again') end
end

local function reset(catalog, photo)
  activate(catalog, photo)
  write(catalog, 'Caduceus: mark', function() photo:applyDevelopSettings({ [MARK_KEY] = MARK_VALUE }) end)
  LrApplicationView.switchToModule('develop')
  LrTasks.sleep(2)
  if not isActive(catalog, photo) then error('Another photo was selected: leave Lightroom alone while this runs') end
  LrDevelopController.resetAllDevelopAdjustments()
  if not waitFor(function() return photo:getDevelopSettings()[MARK_KEY] ~= MARK_VALUE end) then
    error('Reset did not work: open the photo in Develop and try again')
  end
  LrTasks.sleep(HOLD)
  LrApplicationView.switchToModule('library')
  LrTasks.sleep(HOLD)
end

local function points(curve) return type(curve) == 'table' and table.concat(curve, ' ') or tostring(curve) end

-- What the photo's settings have against the step: a list of differences, empty when right
local function differences(s, now, base, preset, set)
  local out = {}
  local function check(name, want, got)
    if want ~= got then out[#out + 1] = string.format('%s is %s, not %s', name, tostring(got), tostring(want)) end
  end
  check('profile', s.look == '' and '' or s.look .. set, type(now.Look) == 'table' and now.Look.Name or '')
  check('camera profile', s.camera, now.CameraProfile)
  check('white balance', 'As Shot', now.WhiteBalance)
  for k, v in pairs(base) do                             -- the colour sliders: the preset's, else as after Reset
    if k:find('^%a+Adjustment%a+$') then check(k, preset[k] or v, now[k]) end
  end
  for _, k in ipairs(CURVES) do check(k, points(preset[k] or base[k]), points(now[k])) end
  for k in pairs(EFFECT_KEYS) do check(k, s.settings and s.settings[k] or base[k], now[k]) end
  return out
end

-- Puts the step on the photo. Returns what is still not right.
local function apply(catalog, photo, s, name, preset, base, set)
  local want, bad = preset:getSetting() or {}, nil
  local function right()
    bad = differences(s, photo:getDevelopSettings(), base, want, set)
    return #bad == 0
  end
  for _ = 1, ATTEMPTS do
    reset(catalog, photo)
    write(catalog, name, function() photo:applyDevelopPreset(preset) end)
    if s.settings then write(catalog, name, function() photo:applyDevelopSettings(s.settings) end) end
    if waitFor(right) then
      LrTasks.sleep(HOLD)
      if right() then break end
    end
  end
  return bad, right
end

local function export(photo, folder, name)
  local path = LrPathUtils.child(folder, name .. '.jpg')
  if LrFileUtils.exists(path) then LrFileUtils.delete(path) end
  LrExportSession({
    photosToExport = { photo },
    exportSettings = {
      LR_format = 'JPEG',
      LR_jpeg_quality = 1,
      LR_jpeg_useLimitSize = false,
      LR_export_colorSpace = 'sRGB',
      LR_export_destinationType = 'specificFolder',
      LR_export_destinationPathPrefix = folder,
      LR_export_useSubfolder = false,
      LR_collisionHandling = 'overwrite',
      LR_renamingTokensOn = true,
      LR_tokens = name,                  -- plain text: the file is name.jpg
      LR_extensionCase = 'lowercase',
      LR_size_doConstrain = false,
      LR_outputSharpeningOn = false,
      LR_useWatermark = false,
      LR_includeVideoFiles = false,
      LR_minimizeEmbeddedMetadata = false,   -- the file keeps its Develop settings
    },
  }):doExportOnCurrentTask()
  return LrFileUtils.exists(path)
end

local function exportFolder()
  local folder = LrPathUtils.child(LrPathUtils.getStandardFilePath('desktop'), FOLDER)
  if LrFileUtils.exists(folder) then return folder end
  local picked = LrDialogs.runOpenPanel({ title = 'Choose the folder for the exports', canChooseFiles = false,
    canChooseDirectories = true, allowsMultipleSelection = false })
  return picked and picked[1]
end

-- All steps of one photo. Returns how many files were made and how many are not right.
local function runPhoto(catalog, original, prefix, steps, found, sets, folder, log, progress)
  local photo = workingCopy(catalog, original)
  reset(catalog, photo)
  local base = photo:getDevelopSettings()
  local made, wrong = 0, 0
  for _, s in ipairs(steps) do
    if progress:isCanceled() then break end
    local name = prefix .. '-' .. s.file
    progress:setCaption(name)
    local bad, right = apply(catalog, photo, s, name, found[s.preset], base, sets[s.preset])
    local exported = export(photo, folder, name)
    if #bad == 0 and not right() then bad = { 'the settings changed during the export' } end
    if not exported then bad[#bad + 1] = 'no file was made' end
    if #bad == 0 then log('ok    ' .. name) else wrong = wrong + 1; log('WRONG ' .. name .. ': ' .. table.concat(bad, ', ')) end
    made = made + 1
    progress:step()
  end
  return made, wrong
end

function Core.run(kind)
  local steps, catalog = STEPS[kind], LrApplication.activeCatalog()
  local photos = catalog:getTargetPhotos()
  if #photos == 0 or #photos > MAX_PHOTOS[kind] then
    LrDialogs.message(TITLE, string.format('Select %s first.', MAX_PHOTOS[kind] == 1 and 'one photo' or '1 to 5 photos'), 'info')
    return
  end
  local found, sets = presetsByName()
  local missing = missingPresets(steps, found)
  if #missing > 0 then
    LrDialogs.message(TITLE, 'Import the presets first: Develop, Presets panel, +, Import Presets, all .xmp files in the '
      .. FOLDER .. ' folder.\n\nNot found: ' .. table.concat(missing, ', '), 'warning')
    return
  end
  local first = photos[1]:getFormattedMetadata('fileName')
  if WANTED[kind] and not first:find(WANTED[kind], 1, true)
    and LrDialogs.confirm(TITLE, 'This photo is ' .. first .. ', not ' .. WANTED[kind] .. '. Use it?', 'Use it', 'Cancel') ~= 'ok' then return end
  local folder = exportFolder()
  if not folder then return end

  local file = assert(io.open(LrPathUtils.child(folder, LOG), 'a'))
  local function log(line) file:write(line, '\n'); file:flush() end
  log(string.format('\n%s, %s, Lightroom %s', kind, os.date('%Y-%m-%d %H:%M'), LrApplication.versionString()))
  local progress = LrProgressScope({ title = TITLE })
  local total, made, wrong = #steps * #photos, 0, 0
  local done = 0
  local scope = {
    isCanceled = function() return progress:isCanceled() end,
    setCaption = function(_, text) progress:setCaption(text) end,
    step = function() done = done + 1; progress:setPortionComplete(done, total) end,
  }
  local ok, err = LrTasks.pcall(function()
    for i, photo in ipairs(photos) do
      local prefix = kind == 'photos' and 'photo' .. i or kind
      log(prefix .. ' = ' .. photo:getFormattedMetadata('fileName'))
      local m, w = runPhoto(catalog, photo, prefix, steps, found, sets, folder, log, scope)
      made, wrong = made + m, wrong + w
      if progress:isCanceled() then break end
    end
  end)
  progress:done()
  catalog:setSelectedPhotos(photos[1], photos)
  if not ok then log('STOPPED: ' .. tostring(err)) end
  file:close()
  if not ok then error(err, 0) end
  LrDialogs.message(TITLE, string.format('%d of %d exports made in %s.\n%s', made, total, folder,
    wrong == 0 and 'All settings were right.' or wrong .. ' did not get the right settings: see ' .. LOG .. '.'),
    wrong == 0 and 'info' or 'warning')
end

function Core.start(kind)
  LrTasks.startAsyncTask(function()
    local ok, err = LrTasks.pcall(Core.run, kind)
    if not ok then LrDialogs.message(TITLE .. ': stopped', tostring(err), 'critical') end
  end)
end

return Core
