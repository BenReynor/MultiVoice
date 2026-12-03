import ast
from pathlib import Path

import idioma


def test_cada_guia_tiene_traduccion():
    tree = ast.parse(Path("ajustes.py").read_text(encoding="utf-8"))
    method = next(node for node in ast.walk(tree)
                  if isinstance(node, ast.FunctionDef) and node.name == "_build_other_apps")
    assignment = next(node for node in ast.walk(method)
                      if isinstance(node, ast.Assign)
                      and any(isinstance(t, ast.Name) and t.id == "guides" for t in node.targets))
    assert len(assignment.value.elts) == 9
    for item in assignment.value.elts:
        description = item.elts[1]
        assert isinstance(description, ast.Call) and description.func.id == "t"
        text = ast.literal_eval(description.args[0])
        assert text in idioma._ES and idioma._ES[text] != text
