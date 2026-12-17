local paste = require('plugins/paste')
local fm = require('plugins/fm')
require('plugins/complete-filename')
local autoclose = require('plugins/autoclose')
autoclose.enabled = function() return not paste.active() and not fm.active() and not fm.is_preview() end

local colorizer = require('plugins/colorizer')
colorizer.three = true
colorizer.six = true

local lspc = require('plugins/lspc')
-- The plugin returns an empty table when vis lacks the communicate patch.
if not lspc.ls_map then return { fm = fm } end

lspc.key_filter = function(mode, key)
	if fm.is_preview() then return false end
	if not fm.active() then return true end
	if mode == vis.modes.NORMAL then fm.handle_key(key) end
	return false
end
lspc.ls_map.python.roots = {
	'pyproject.toml', 'requirements.txt', 'setup.py', 'setup.cfg',
}

local deno = {
	name = 'deno',
	cmd = 'deno lsp',
	roots = {'deno.json', 'deno.jsonc'},
	init_options = {enable = true, lint = true},
	settings = {deno = {enable = true, lint = true}},
	formatting_options = {tabSize = 4, insertSpaces = false},
}
-- Resolve each window separately so Deno and Node projects can coexist.
local select_js_server = require('config/javascript')
lspc.resolve_server = function(syntax, win)
	local default = lspc.ls_map[syntax]
	if syntax ~= 'javascript' and syntax ~= 'typescript' then return default end
	return select_js_server(win and win.file and win.file.path, deno, default)
end

return { fm = fm }
