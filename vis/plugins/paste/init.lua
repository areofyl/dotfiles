-- Buffer bracketed terminal pastes so text bypasses mappings and autoindent.
local M = {}
local state
function M.active() return state ~= nil end

local function terminal(sequence)
	io.stdout:write(sequence)
	io.stdout:flush()
end

vis.events.subscribe(vis.events.START, function() terminal('\27[?2004h') end)
vis.events.subscribe(vis.events.QUIT, function() terminal('\27[?2004l') end)

vis.events.subscribe(vis.events.INPUT, function(text)
	if state then
		state.chunks[#state.chunks + 1] = text
		return true
	end
end)

vis.events.subscribe(vis.events.TERM_CSI, function(command, argument)
	if command ~= 126 then return end -- CSI ... ~
	if argument == 200 and not state then
		local win = vis.win
		if not win then return end
		state = {win = win, mode = vis.mode, chunks = {}, keys = {}}
		vis.mode = vis.modes.INSERT
		local function capture(key, text)
			state.keys[#state.keys + 1] = key
			win:map(vis.modes.INSERT, key, function()
				state.chunks[#state.chunks + 1] = text
				return true
			end)
		end
		capture('<Enter>', '\n')
		capture('<Tab>', '\t')
		capture('<Escape>', '\27')
		capture('<Backspace>', '\127')
		for byte = 1, 26 do
			if byte ~= 9 and byte ~= 13 then
				capture('<C-' .. string.char(96 + byte) .. '>', string.char(byte))
			end
		end
	elseif argument == 201 and state then
		local pasted = state
		for _, key in ipairs(pasted.keys) do pasted.win:unmap(vis.modes.INSERT, key) end
		state = nil
		vis:insert(table.concat(pasted.chunks))
		vis.mode = pasted.mode
	end
end)

return M
