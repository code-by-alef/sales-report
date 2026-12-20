# Relatório de Vendas / Sales Report

[Português](#português) · [English](#english)

## Português

Uma pequena loja pode usar esta página local no fechamento das vendas. Escolha um período para conferir o valor vendido, o número de pedidos, as unidades vendidas e o ticket médio. A página mostra a evolução das vendas e os cinco produtos com mais unidades vendidas.

### Usar no Windows

Baixe e extraia o ZIP em [Releases](https://github.com/code-by-alef/sales-report/releases) ou use uma cópia do repositório. Mantenha o lançador na pasta extraída com os demais arquivos.

1. Abra [SalesReport.bat](SalesReport.bat). Use Python 3.11 ou superior. Na primeira execução, o lançador precisa de internet para instalar as dependências no ambiente virtual do projeto.
2. A página abre com os dados fictícios de uma papelaria. Baixe o [CSV de exemplo](examples/vendas.csv) ou selecione um arquivo próprio e clique em **Carregar CSV**.
3. Escolha as duas datas e clique em **Aplicar período**. Ambas as datas entram no cálculo.
4. Clique em **Exportar PowerPoint**. O arquivo `.pptx` reúne o resumo e os gráficos de linha e de barras. No PowerPoint, use **Editar Dados** no gráfico para alterar os valores.

Caso o navegador não abra automaticamente, copie o endereço exibido no terminal. Pressione `Ctrl+C` no terminal para desligar. Os oito CSVs carregados mais recentemente ficam em memória durante a execução.

### Formato do CSV

Use UTF-8, vírgula como separador e o cabeçalho `date,order_id,sku,product_name,quantity,unit_price`. Cada linha representa um item de venda. O arquivo pode ter até 1 MiB e 5.000 itens.

| Coluna | Formato |
| --- | --- |
| `date` | Data no formato AAAA-MM-DD. |
| `order_id` | Código do pedido. Repita o código quando um pedido tiver vários itens. |
| `sku` | Código do produto. Os zeros à esquerda são preservados. |
| `product_name` | Nome do produto. Use aspas quando houver vírgulas. |
| `quantity` | Quantidade inteira de 1 a 9.999. |
| `unit_price` | Valor unitário em reais de 0 a 99999.99, com ponto decimal e até duas casas. |

As consultas SQLite somam quantidade × preço unitário e contam pedidos distintos no intervalo. O ticket médio divide o total vendido pelo número de pedidos. Descontos e devoluções ficam fora desse cálculo. O ranking agrupa por SKU e usa o nome mais recente do produto no período.

### Testar

Em um ambiente virtual ativo, execute na raiz do projeto:

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m sales_report.launcher
```

O comando `SalesReport.bat --check` verifica a inicialização da página e a exportação em PowerPoint sem abrir o navegador.

## English

A small shop can use this local web page to review sales at the end of a period. Choose a date range to see sales, order count, units sold, average order value, a sales trend, and the five products with the most units sold.

### Run on Windows

Download and extract the ZIP from [Releases](https://github.com/code-by-alef/sales-report/releases), or use a copy of the repository. Keep the launcher in the extracted folder with the rest of the files.

1. Open [SalesReport.bat](SalesReport.bat) with Python 3.11 or later. The launcher needs an internet connection on the first run to install dependencies in the project's virtual environment.
2. The page opens with fictional stationery shop sales. Download the [example CSV](examples/vendas.csv) or choose your own file and select **Carregar CSV**.
3. Select both dates and click **Aplicar período**. Both dates are included in the calculation.
4. Click **Exportar PowerPoint**. The `.pptx` contains a summary plus a line chart and a bar chart. Use PowerPoint's **Edit Data** feature to change chart values.

If the browser does not open automatically, copy the address shown in the terminal. Press `Ctrl+C` in the terminal to stop the app. The eight most recently uploaded CSV files are held in memory while the app is running.

### CSV format

Use UTF-8, comma separators, and the exact header `date,order_id,sku,product_name,quantity,unit_price`. Each row represents one sale item. A file can have up to 1 MiB and 5,000 items.

| Column | Format |
| --- | --- |
| `date` | Date in YYYY-MM-DD format. |
| `order_id` | Order identifier. Repeat it for multiple items in the same order. |
| `sku` | Product identifier. Leading zeros are preserved. |
| `product_name` | Product name. Quote names containing commas. |
| `quantity` | Whole number from 1 to 9,999. |
| `unit_price` | BRL unit price from 0 through 99999.99, using a decimal point and up to two fractional digits. |

SQLite queries sum quantity × unit price and count distinct orders in the date range. Average order value divides total sales by the number of orders. Discounts and returns are outside this calculation. The ranking groups by SKU and uses the product's most recent name within the period.

### Test

Activate a virtual environment and run these commands from the project root:

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m sales_report.launcher
```

Run `SalesReport.bat --check` to verify startup and PowerPoint export without opening the browser.

## Licença / License

[MIT](LICENSE) · [Changelog](CHANGELOG.md) · [Security policy](SECURITY.md)
