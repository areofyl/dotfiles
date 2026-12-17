local fs = require('plugins/fm/fs')
local json = require('plugins/lspc/json')
local source = debug.getinfo(1, 'S').source:sub(2):match('(.*/)')
local M, jobs, serial = {}, {}, 0
local completed = {}

local function decode(content)
	-- Keep the potentially large, ASCII-only image payload out of JSON
	-- string processing; it is decoded once when first displayed.
	local graphics = content:match('"graphics_hex"%s*:%s*"([%da-f]+)"')
	if graphics then content = content:gsub('"graphics_hex"%s*:%s*"[%da-f]+"', '"graphics_hex":""', 1) end
	local result = json.decode(content)
	if graphics then result.graphics_hex = graphics end
	return result
end

function M.start(args, callback)
	local command = 'python3 ' .. fs.esc(source .. 'worker.py')
	for _, arg in ipairs(args) do command = command .. ' ' .. fs.esc(tostring(arg)) end
	if not vis.communicate then
		local data = fs.output(command)
		local ok, result = pcall(decode, data or '')
		callback(ok and result or {kind = 'error', text = 'Preview helper failed\n'})
		return
	end
	serial = serial + 1
	local name = 'vis-fm:' .. serial
	local job = {output = os.tmpname(), errors = {}, callback = callback}
	jobs[name] = job
	-- Large process responses can be truncated at EXIT by older vis builds.
	-- Read the completed result file after the worker has exited instead.
	job.fd = vis:communicate(name, 'exec ' .. command .. ' > ' .. fs.esc(job.output))
	if not job.fd then
		jobs[name] = nil
		os.remove(job.output)
		callback({kind = 'error', text = 'Could not start preview helper\n'})
	end
end

vis.events.subscribe(vis.events.PROCESS_RESPONSE, function(name, event, code, data)
	local job = jobs[name]
	if not job then return end
	if event == 'STDERR' then
		if #job.errors < 4 then job.errors[#job.errors + 1] = data:sub(1, 512) end
	elseif event == 'EXIT' or event == 'SIGNAL' then
		jobs[name] = nil
		if job.fd then job.fd:close() end
		local file = io.open(job.output, 'rb')
		local content = file and file:read(10 * 1024 * 1024) or ''
		if file then file:close() end
		os.remove(job.output)
		local ok, result = pcall(decode, content)
		if event ~= 'EXIT' or code ~= 0 or not ok or type(result) ~= 'table' then
			local detail = table.concat(job.errors)
			if detail == '' and not ok then detail = tostring(result) end
			result = {kind = 'error', text = 'Preview helper failed\n' .. detail, label = 'Unavailable'}
		end
		completed[#completed + 1] = {callback = job.callback, result = result}
	end
end)

-- Apply results outside PROCESS_RESPONSE: starting a replacement worker from
-- an exit callback can lose process notifications in older vis builds.
vis.events.subscribe(vis.events.UI_DRAW, function()
	local ready = completed
	completed = {}
	for _, item in ipairs(ready) do item.callback(item.result) end
end)

vis.events.subscribe(vis.events.QUIT, function()
	for _, job in pairs(jobs) do
		if job.fd then job.fd:close() end
		os.remove(job.output)
	end
	jobs = {}
end)

return M
