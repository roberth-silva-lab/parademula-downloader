# ParaDeMula Downloader

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Tkinter](https://img.shields.io/badge/UI-Tkinter-F4B942)
![yt-dlp](https://img.shields.io/badge/Download-yt--dlp-FF0000)
![FFmpeg](https://img.shields.io/badge/Conversao-FFmpeg-007808?logo=ffmpeg&logoColor=white)
![Windows](https://img.shields.io/badge/Sistema-Windows-0078D6?logo=windows&logoColor=white)

Aplicativo desktop para baixar musica, baixar video e converter arquivos locais para MP3.

## O que o aplicativo faz

- baixa musica do YouTube
- baixa video do YouTube
- converte arquivos locais para MP3
- mostra barra de progresso e historico
- permite escolher a pasta onde salvar os arquivos

## Como usar

Voce pode usar o `ParaDeMula Downloader` de 2 formas.

### Forma 1: baixar e instalar

Se voce quer a forma mais simples de usar:

1. baixe o instalador:
   [ParaDeMulaDownloader-Setup.exe](https://github.com/roberth-silva-lab/parademula-downloader/releases/latest/download/ParaDeMulaDownloader-Setup.exe)
2. execute o arquivo
3. avance na instalacao
4. abra o app pelo atalho criado automaticamente

### Forma 2: clonar o repositorio e preparar automaticamente

Se voce prefere baixar o projeto e deixar a configuracao automatica:

1. clone o repositorio:

```powershell
git clone https://github.com/roberth-silva-lab/parademula-downloader.git
```

2. entre na pasta do projeto:

```powershell
cd parademula-downloader
```

3. execute o arquivo:

```powershell
Preparacao.bat
```

O `Preparacao.bat` tenta:

- instalar Python
- instalar FFmpeg
- instalar as dependencias do projeto
- criar um atalho na area de trabalho

## Menu principal

Ao abrir o aplicativo, voce vai encontrar 3 opcoes:

- `Baixar musica`
- `Baixar video`
- `Converter para MP3`

## Como baixar musica

1. clique em `Baixar musica`
2. cole o link do YouTube
3. escolha o formato `MP3` ou `M4A`
4. escolha a pasta de destino
5. clique em `Baixar musica agora` ou pressione `Enter`

![Baixando musica](./docs/images/apresentacao/baixando.png)

## Como baixar video

1. clique em `Baixar video`
2. cole o link do YouTube
3. escolha o formato `MP4` ou `WEBM`
4. escolha a pasta de destino
5. clique em `Baixar video agora` ou pressione `Enter`

![Baixando video](./docs/images/apresentacao/baixarvideo.png)

## Como converter arquivo para MP3

1. clique em `Converter para MP3`
2. clique em `Escolher arquivo`
3. selecione um arquivo do computador
4. escolha a pasta de destino
5. clique em `Converter agora` ou pressione `Enter`

![Convertendo arquivo](./docs/images/apresentacao/converterarquivo.png)

## Capturas de tela

### Tela inicial

![Tela inicial](./docs/images/apresentacao/telainicial.png)

### Abertura do aplicativo

![Abrindo o app](./docs/images/apresentacao/abrirapp.png)

## Requisitos

- Windows
- Python 3.10 ou superior
- FFmpeg

## Estrutura principal

```text
baixarmusica/
├── docs/
├── downloader_app/
├── installer/
├── scripts/
├── main.py
├── Preparacao.bat
├── requirements.txt
└── README.md
```
