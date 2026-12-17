local jobs = require('plugins/fm/jobs')
local style = require('plugins/fm/style')
local M, panes, serial = {}, {}, 0

local function alive(win)
	for current in vis:windows() do if current == win then return true end end
	return false
end

local function emit(data)
	io.stdout:write(data)
	io.stdout:flush()
end

local function clear_image(state)
	if state.image_id then
		emit(string.format('\27_Ga=d,d=I,i=%d,q=2\27\\', state.image_id))
		state.image_id = nil
	end
end

local function lexer_for(path)
	local name = path:match('[^/]+$') or path
	for language, config in pairs(vis.ftdetect and vis.ftdetect.filetypes or {}) do
		for _, pattern in ipairs(config.ext or {}) do
			if name:match(pattern) then return config.alt_name or language end
		end
	end
end

local function show(state, result, path)
	if not alive(state.win) then return end
	clear_image(state)
	state.result, state.path = result, path
	local win = state.win
	win:set_syntax(nil)
	win.file:delete(0, win.file.size)
	win.file:insert(0, result.text or '')
	win.file.modified = false
	win.selection:to(1, 1)
	if result.kind == 'text' then
		local lexer = lexer_for(path)
		if lexer then pcall(win.set_syntax, win, lexer) end
	elseif result.kind == 'image' then
		state.image_id = result.image_id
		if not result.graphics then
			result.graphics = result.graphics_hex:gsub('..', function(byte) return string.char(tonumber(byte, 16)) end)
			result.graphics_hex = nil
		end
		emit(result.graphics)
	end
	win:draw()
	-- UI_DRAW runs after vis has prepared the terminal frame. Drawing only
	-- this window there leaves its contents/status one input event behind.
	state.rendering = true
	vis:redraw()
	state.rendering = false
end

function M.close(session)
	local state = session.preview
	if not state then return end
	session.preview = nil
	panes[state.win] = nil
	state.closed = true
	clear_image(state)
	if alive(state.win) then
		state.win.fm_preview = nil
		if not state.win:close(true) then
			vis.win = state.win
			vis:command('new')
			state.win:close(true)
		end
	end
	if state.scratch then os.remove(state.scratch) end
	if vis.ui.layout == vis.ui.layouts.VERTICAL then vis.ui.layout = state.layout end
	if alive(state.browser) then vis.win = state.browser end
end

function M.toggle(session)
	if session.preview then M.close(session); return end
	local old = vis.win
	local layout = vis.ui.layout
	vis:command('vsplit')
	if vis.win == old then vis:info('Cannot open preview split'); return end
	-- vis inserts the new window on the left. Keep the listing there.
	local browser = vis.win
	if session.attach then session.attach(browser) end
	local scratch = os.tmpname()
	vis.win = old
	vis:command('e ' .. scratch)
	old = vis.win
	old.fm_preview = true
	old:set_syntax(nil)
	old.options.numbers = false
	old.options.relativenumbers = false
	old.options.showtabs = false
	old.options.showeof = false
	session.preview_cache = session.preview_cache or {}
	session.preview_cache_order = session.preview_cache_order or {}
	local state = {win = old, browser = browser, layout = layout, scratch = scratch,
		cache = session.preview_cache, cache_order = session.preview_cache_order, session = session}
	session.preview, panes[old] = state, state
	old.file.modified = false
	for _, mode in ipairs({vis.modes.NORMAL, vis.modes.VISUAL, vis.modes.VISUAL_LINE}) do
		for _, key in ipairs({'i', 'I', 'a', 'A', 'o', 'O', 'r', 'R', 'c', 'C',
			'd', 'D', 'x', 'X', 's', 'S', 'P', 'u', 'U', '.', '~', 'J', '>', '<'}) do
			old:map(mode, key, function() vis:info('Preview only — open the file from the listing'); return true end)
		end
		old:map(mode, 'q', function() M.close(session); return true end)
		old:map(mode, 'p', function() M.close(session); return true end)
	end
	old:map(vis.modes.NORMAL, '<Enter>', function() vis.win = browser; return true end)
	vis.win = browser
	M.update(session)
end

function M.update(session)
	local state = session.preview
	if not state or state.closed or state.suspended or state.rendering then return end
	if not alive(state.browser) or state.browser.file.name ~= session.path then
		M.close(session)
		return
	end
	if not alive(state.win) then session.preview = nil; return end
	if state.browser.file.modified then return end -- do not follow unsaved rename text
	local line = state.browser.file.lines[state.browser.selection.line]
	local name = line and line:gsub('\n$', '')
	if not name or name == '' then return end
	local path = session.dir .. '/' .. name:gsub('/$', '')
	local width = math.max(1, state.win.width - 1)
	local height = math.max(1, state.win.height - 3)
	local backend = ((os.getenv('KITTY_WINDOW_ID') or os.getenv('TERM') == 'xterm-kitty')
		and not os.getenv('TMUX') and not os.getenv('STY')) and 'kitty' or 'symbols'
	local key = table.concat({path, width, height, (session.preview_generations or {})[session.dir] or 0, backend}, '\0')
	state.wanted = key
	if state.current == key then return end
	if state.cache[key] then
		state.current = key
		state.loading = nil
		show(state, state.cache[key], path)
		return
	end
	if state.loading ~= key then
		state.loading, state.current = key, nil
		show(state, {kind = 'loading', text = 'Loading preview…\n'}, path)
	end
	if state.busy then return end
	state.busy = true
	serial = serial + 1
	-- This vis build emits indexed colors. Kitty's third diacritic carries
	-- the high ID byte; foreground index 42 carries the low byte.
	local image_id = (1 + ((os.time() + serial) % 255)) * 0x1000000 + 42
	jobs.start({'preview', path, width, height, image_id, backend}, function(result)
		state.busy = false
		if state.closed then return end
		state.cache[key] = result
		state.cache_order[#state.cache_order + 1] = key
		if #state.cache_order > 8 then state.cache[table.remove(state.cache_order, 1)] = nil end
		-- Recheck the selection; discard stale output after fast navigation.
		M.update(session)
	end)
end

function M.is_window(win) return panes[win] ~= nil end

vis.events.subscribe(vis.events.UI_DRAW, function()
	for _, state in pairs(panes) do M.update(state.session) end
end)

vis.events.subscribe(vis.events.WIN_HIGHLIGHT, function(win)
	local state = panes[win]
	if not state then return end
	local result = state.result
	if result and result.kind == 'directory' then
		style.highlight(win)
		return true
	end
	if result and result.kind == 'image' then
		local id = win.STYLE_LEXER_MAX - 1
		win:style_define(id, 'fore:42')
		win:style(id, 0, win.file.size)
		return true
	end
end, 1)

vis.events.subscribe(vis.events.WIN_STATUS, function(win)
	local state = panes[win]
	if not state then return end
	local label = state.path or 'Loading preview…'
	if state.result and state.result.kind == 'image' then label = label .. ' · image' end
	win:status(label, 'PREVIEW · p/q close')
	return true
end, 1)

vis.events.subscribe(vis.events.FILE_SAVE_PRE, function(file)
	for win in pairs(panes) do
		if win.file == file then vis:info('Preview buffers cannot be saved'); return false end
	end
end, 1)

vis.events.subscribe(vis.events.WIN_CLOSE, function(win)
	local state = panes[win]
	if state then
		panes[win], state.session.preview = nil, nil
		state.closed = true
		clear_image(state)
		if state.scratch then os.remove(state.scratch) end
		if vis.ui.layout == vis.ui.layouts.VERTICAL then vis.ui.layout = state.layout end
	end
end)

vis.events.subscribe(vis.events.QUIT, function()
	for _, state in pairs(panes) do
		state.closed = true
		clear_image(state)
		if state.scratch then os.remove(state.scratch) end
	end
end)

return M
