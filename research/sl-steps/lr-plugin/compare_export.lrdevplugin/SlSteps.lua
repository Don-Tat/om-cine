-- Export the HSL steps of the selected photo (sl_target.py exported as PNG, Develop module).
-- For each of the 8 bands and each of Hue, Saturation, Luminance: set the slider to each value, export as
-- BAND_AXIS_VALUE.png, reset it to 0. First, the baseline is exported with every slider at 0 as baseline.png.
-- Files go to the folder you pick. Settings: sRGB, 16-bit PNG, original size, no sharpening.

local LrApplication = import 'LrApplication'
local LrApplicationView = import 'LrApplicationView'
local LrDevelopController = import 'LrDevelopController'
local LrExportSession = import 'LrExportSession'
local LrTasks = import 'LrTasks'

local SlSteps = {}

-- Lightroom's band names (as the sliders name them) and the values to test
local BANDS = { 'Red', 'Orange', 'Yellow', 'Green', 'Aqua', 'Blue', 'Purple', 'Magenta' }
local AXES = {
  { key = 'hue', param = 'HueAdjustment' },
  { key = 'sat', param = 'SaturationAdjustment' },
  { key = 'lum', param = 'LuminanceAdjustment' },
}
local VALUES = { -100, -80, -60, -40, -20, 20, 40, 60, 80, 100 }
local SETTLE_SECONDS = 2.5   -- wait after each slider change so the preview has updated before export

local function allParams()
  local names = {}
  for _, band in ipairs(BANDS) do
    for _, axis in ipairs(AXES) do
      names[#names + 1] = axis.param .. band
    end
  end
  return names
end

local function resetAll()
  for _, name in ipairs(allParams()) do
    LrDevelopController.setValue(name, 0)
  end
end

-- Wait until Lightroom reports the slider's new value, then a short settle time: an export started too soon
-- gets the previous step's settings.
local function waitForValue(param, value)
  for _ = 1, 100 do
    local v = LrDevelopController.getValue(param)
    if v and math.abs(v - value) < 0.5 then break end
    LrTasks.sleep(0.1)
  end
  LrTasks.sleep(SETTLE_SECONDS)
end

local function exportOne(photo, folder, name)
  local settings = {
    LR_format = 'PNG',
    LR_export_bitDepth = 16,
    LR_export_colorSpace = 'sRGB',
    LR_export_destinationType = 'specificFolder',
    LR_export_destinationPathPrefix = folder,
    LR_export_useSubfolder = false,
    LR_collisionHandling = 'overwrite',
    LR_renamingTokensOn = true,
    LR_tokens = name,                  -- plain text: the file is name.png
    LR_size_doConstrain = false,       -- original size, so every file matches the baseline
    LR_outputSharpeningOn = false,
    LR_includeVideoFiles = false,
    LR_minimizeEmbeddedMetadata = true,
  }
  local session = LrExportSession({ photosToExport = { photo }, exportSettings = settings })
  session:doExportOnCurrentTask()
end

function SlSteps.run(folder, log)
  local catalog = LrApplication.activeCatalog()
  local photo = catalog:getTargetPhoto()
  if not photo then log('no selected photo') return end
  pcall(function() LrApplicationView.switchToModule('develop') end)
  LrTasks.sleep(1)
  resetAll()
  LrTasks.sleep(SETTLE_SECONDS)
  exportOne(photo, folder, 'baseline')
  local count = 0
  for _, band in ipairs(BANDS) do
    for _, axis in ipairs(AXES) do
      for _, value in ipairs(VALUES) do
        local param = axis.param .. band
        LrDevelopController.setValue(param, value)
        waitForValue(param, value)
        local sign = value > 0 and '+' or ''
        exportOne(photo, folder, string.format('%s_%s_%s%d', band:lower(), axis.key, sign, value))
        LrDevelopController.setValue(param, 0)
        count = count + 1
      end
    end
  end
  resetAll()
  log(string.format('done: baseline, %d exports in %s', count, folder))
end

return SlSteps
