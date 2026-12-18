-- Menu entry: pick a folder, then export every HSL slider step (SlSteps.lua).
local LrDialogs = import 'LrDialogs'
local LrTasks = import 'LrTasks'
local SlSteps = dofile(_PLUGIN.path .. '/SlSteps.lua')

LrTasks.startAsyncTask(function()
  local picked = LrDialogs.runOpenPanel({
    title = 'Choose the folder for the exports',
    canChooseFiles = false,
    canChooseDirectories = true,
    allowsMultipleSelection = false,
  })
  if not picked or #picked == 0 then return end
  local ok, err = LrTasks.pcall(SlSteps.run, picked[1], function(msg) LrDialogs.message('HSL slider steps', msg, 'info') end)
  if not ok then LrDialogs.message('HSL slider steps: error', tostring(err), 'critical') end
end)
