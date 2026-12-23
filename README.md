# Sylphie Browser

Navegador para Windows baseado no [ungoogled-chromium](https://github.com/ungoogled-software/ungoogled-chromium-windows), o Chromium sem os serviços do Google.

## Situação

- [x] Nome, ícone e pasta de perfis próprios
- [ ] Primeira compilação no GitHub
- [ ] Proteção de canvas
- [ ] Proteção de fontes
- [ ] Proteção de placa de vídeo (WebGL)

## Compilar no GitHub

Na aba **Actions**, escolha **Build Sylphie Browser (Windows x64)** e clique em **Run workflow**. No fim, o instalador e o ZIP ficam em **Artifacts** por 30 dias.

A compilação é dividida em até 16 partes, porque o GitHub encerra qualquer tarefa após 6 horas. O projeto original levou entre 19 e 32 horas.

## Onde fica cada coisa

| Caminho | Função |
|---|---|
| `branding/apply_branding.py` | Troca nome, identificadores e ícones no código do Chromium |
| `branding/logo.svg` | Logo. Depois de mudar, rode `branding/tools/make_assets.py` |
| `branding/assets/` | Ícones gerados, nos mesmos caminhos do Chromium |
| `patches/` | Alterações no código do navegador |
| `build.py`, `package.py` | Compilação e empacotamento |

## Nunca coloque aqui

Perfis, cookies, proxies ou senhas. O repositório público fica visível para qualquer pessoa.

## Atualizar a base

```
git fetch upstream --tags
git merge <versão>
git submodule update --init
```

Se o Chromium tiver mudado algo que a marca usa, `apply_branding.py` para com uma mensagem dizendo o que mudou.

## Licença

Baseado em ungoogled-chromium e Chromium, sob licença BSD. Veja [LICENSE](LICENSE).
