-- The nearest project marker wins; Deno takes priority within one directory.
return function(path, deno, typescript)
	if not path then return typescript end
	local function exists(dir, name)
		local file = io.open(dir .. '/' .. name, 'r')
		if not file then return false end
		file:close()
		return true
	end
	local dir = path:match('^(.*)/[^/]*$') or '.'
	if dir == '' then dir = '/' end
	while true do
		if exists(dir, 'deno.json') or exists(dir, 'deno.jsonc') then
			return deno
		end
		if exists(dir, 'package.json') or exists(dir, 'tsconfig.json')
			or exists(dir, 'jsconfig.json') then
			return typescript
		end
		if dir == '/' or dir == '.' then break end
		dir = dir:match('^(.*)/[^/]+$') or '.'
		if dir == '' then dir = '/' end
	end
	return typescript
end
