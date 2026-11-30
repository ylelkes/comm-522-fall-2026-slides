-- Append a transition line to each slide's speaker notes, naming the next visible slide.
local function hidden(block)
  return block.attributes and block.attributes["visibility"] == "hidden"
end

function Pandoc(doc)
  local heads, n = {}, 0
  for _, block in ipairs(doc.blocks) do
    if block.t == "Header" and block.level == 2 then
      heads[#heads + 1] = { title = pandoc.utils.stringify(block.content), hidden = hidden(block) }
    end
  end
  for _, block in ipairs(doc.blocks) do
    if block.t == "Header" and block.level == 2 then
      n = n + 1
    elseif block.t == "Div" and block.classes:includes("notes") then
      local next_title
      for j = n + 1, #heads do
        if not heads[j].hidden then next_title = heads[j].title; break end
      end
      if next_title then
        block.content:insert(pandoc.Para({pandoc.Strong("Transition: "), pandoc.Str("next, " .. next_title)}))
      else
        block.content:insert(pandoc.Para({pandoc.Strong("Close: "), pandoc.Str("Pause for final questions and collect the exit response.")}))
      end
    end
  end
  return doc
end
