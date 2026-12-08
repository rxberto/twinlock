# Empieza aquí

## Una sola vez

1. En el Mac, descomprime la carpeta `twinlock` y ábrela en la Terminal: `cd ~/Downloads/twinlock`
2. Escribe `claude` y acepta confiar en la carpeta.
3. Pega esto:

```
Vamos a construir Twinlock siguiendo el plan de esta carpeta. Lee CLAUDE.md y docs/plan/PLAN.md y haz esto:

1. Comprueba que tengo git, gh y uv; si falta algo, dime cómo instalarlo. Con `gh auth status`, enséñame qué cuenta de GitHub se va a usar y espera a que te confirme: tiene que ser la mía personal, no una organización de trabajo.
2. Inicia git en la rama main, haz el primer commit y crea el repo público con `gh repo create twinlock --public --source . --push`.
3. Haz la fase 1 completa siguiendo .claude/skills/fase/SKILL.md.

Al terminar, dame el enlace al PR y para.
```

## Para cada fase siguiente

Desde el 8 de diciembre de 2026, Claude Code deja cada PR en verde y revisado y sigue con la siguiente fase sin esperar (decisión 14). Los PR van uno encima de otro, así que se fusionan en orden.

1. Prueba lo que diga el PR de la fase (5 minutos) y, si te convence, pulsa **Merge**. Se puede desde el móvil.
2. Si algo no te gusta, díselo a Claude Code y lo arregla en la fase en curso.
3. Para empezar una sesión nueva: `/clear`, el modelo de la tabla de `PLAN.md` con `/model` y `/effort`, y `/fase`.

## Si se corta a medias

Vuelve a entrar con `claude` y escribe `/fase`. El estado está guardado en `ESTADO.md` y en la rama.
