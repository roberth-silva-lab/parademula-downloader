# ParaDeMula Downloader

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Tkinter](https://img.shields.io/badge/UI-Tkinter-F4B942)
![yt-dlp](https://img.shields.io/badge/Download-yt--dlp-FF0000)
![FFmpeg](https://img.shields.io/badge/Conversao-FFmpeg-007808?logo=ffmpeg&logoColor=white)
![Windows](https://img.shields.io/badge/Sistema-Windows-0078D6?logo=windows&logoColor=white)

Aplicativo desktop para Windows que pesquisa no YouTube, baixa audio ou video, organiza uma fila de downloads, toca musicas baixadas e converte arquivos locais para MP3.

## Nova versao 2.0.0

A versao 2.0 deixa o app mais simples de usar:

- busca musicas direto pelo nome, artista ou link do YouTube
- mostra resultados com imagem, titulo, canal e duracao quando disponivel
- permite selecionar varios resultados e baixar em fila
- mostra progresso por item
- identifica musicas ja baixadas
- toca musicas baixadas dentro do proprio app
- possui biblioteca local de musicas
- salva configuracoes em arquivo local
- permite escolher quantidade de resultados: 10, 20, 30 ou 50
- baixa somente o arquivo final, sem salvar imagem/capa separada
- permite baixar audio em MP3/M4A e video em MP4/WEBM
- converte arquivos locais para MP3
- inclui FFmpeg no instalador

## Baixar e instalar

Baixe a versao mais recente pela release:

[ParaDeMulaDownloader-Setup-2.0.0.exe](https://github.com/roberth-silva-lab/parademula-downloader/releases/latest/download/ParaDeMulaDownloader-Setup-2.0.0.exe)

Depois:

1. execute o instalador
2. avance na instalacao
3. abra o app pelo atalho criado
4. pesquise uma musica ou cole um link do YouTube

## Como usar

### Buscar e baixar

1. digite o nome da musica, artista ou cole um link do YouTube
2. clique em `Pesquisar` ou pressione `Enter`
3. selecione um ou mais resultados
4. clique em `Baixar selecionadas`
5. acompanhe a fila de downloads

### Tocar musicas baixadas

1. baixe uma musica em audio
2. clique em `Tocar` quando ela aparecer como baixada
3. use o player local para pausar, continuar ou parar

### Configuracoes

Clique em `Configuracoes` para definir:

- tipo padrao: audio ou video
- formato de audio: MP3 ou M4A
- formato de video: MP4 ou WEBM
- quantidade de resultados da busca
- pasta de musicas
- pasta de videos
- pasta de conversoes
- conversao de arquivo local para MP3

As configuracoes ficam salvas automaticamente.

## Pastas padrao

Na versao instalada, o app usa pastas do usuario por padrao:

```text
Musicas: C:\Users\SEU_USUARIO\Music\ParaDeMula Downloader\audios
Videos:  C:\Users\SEU_USUARIO\Videos\ParaDeMula Downloader
MP3:     C:\Users\SEU_USUARIO\Music\ParaDeMula Downloader\convertidos_mp3
```

## Capturas de tela

As imagens abaixo podem ser atualizadas com a interface da versao 2.0:

### Tela inicial

![Tela inicial](./docs/images/apresentacao/telainicial.png)

### Busca e fila

![Busca e fila](./docs/images/apresentacao/baixando.png)

### Conversao

![Conversao](./docs/images/apresentacao/converterarquivo.png)

## Rodar pelo codigo

Se quiser executar pelo codigo-fonte:

```powershell
git clone https://github.com/roberth-silva-lab/parademula-downloader.git
cd parademula-downloader
pip install -r requirements.txt
python main.py
```

## Gerar o executavel e instalador

Instale as dependencias de build:

```powershell
pip install -r requirements-build.txt
```

Gere a release:

```powershell
.\scripts\build_release.ps1
```

Arquivos gerados:

```text
dist\ParaDeMula Downloader\ParaDeMula Downloader.exe
release\ParaDeMulaDownloader-Setup-2.0.0.exe
```

## Requisitos para desenvolvimento

- Windows
- Python 3.10 ou superior
- FFmpeg no PATH para desenvolvimento local
- Inno Setup 6 para gerar o instalador

O instalador final ja inclui FFmpeg.

## Estrutura principal

```text
parademula-downloader/
|-- docs/
|-- downloader_app/
|-- installer/
|-- scripts/
|-- main.py
|-- Preparacao.bat
|-- requirements.txt
|-- requirements-build.txt
`-- README.md
```
