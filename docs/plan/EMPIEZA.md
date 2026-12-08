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

1. Prueba lo que te diga el PR (5 minutos) y, si te convence, pulsa **Merge**. Se puede desde el móvil.
2. En Claude Code: `/clear`
3. Mira en la tabla de `PLAN.md` qué modelo toca y cámbialo con `/model` y `/effort`.
4. `/fase`

Si algo no te gusta, no fusiones: díselo en la misma conversación y que lo arregle.

## Si se corta a medias

Vuelve a entrar con `claude` y escribe `/fase`. El estado está guardado en `ESTADO.md` y en la rama.
