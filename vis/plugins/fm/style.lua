local M = {}
local definitions = {
	file = 'fore:#ffffff', directory = 'fore:#2fafff,bold',
	link = 'fore:#00d3d0,italics', executable = 'fore:#44bc44',
	hidden = 'fore:#989898', broken = 'fore:#ff5f59,bold',
}
local order = {'file', 'directory', 'link', 'executable', 'hidden', 'broken'}

function M.kind(name, metadata)
	local kind = metadata and metadata.kind
	if kind == 'broken' or kind == 'link' then return kind end
	if name:sub(1, 1) == '.' and name ~= '..' then return 'hidden' end
	if kind == 'directory' or name:sub(-1) == '/' or name == '..' then return 'directory' end
	if kind == 'executable' then return kind end
	return 'file'
end

function M.highlight(win, metadata)
	local ids = {}
	for id, name in ipairs(order) do
		ids[name] = id
		win:style_define(id, definitions[name])
	end
	local range = win.viewport.bytes
	local content = win.file:content(range)
	local offset = range.start
	for line in content:gmatch('[^\n]*\n?') do
		if line == '' then break end
		local name = line:gsub('\n$', '')
		local entry = metadata and metadata[name:gsub('/$', '')]
		win:style(ids[M.kind(name, entry)], offset, offset + #line)
		offset = offset + #line
	end
end

return M
