// ECharts com só os módulos usados pelo dashboard, para o pacote final ficar menor.
// Todo gráfico importa o `echarts` daqui, nunca do pacote inteiro.

import { BarChart, LineChart, MapChart, ScatterChart } from 'echarts/charts'
import {
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
  VisualMapComponent,
} from 'echarts/components'
import * as echarts from 'echarts/core'
import { LabelLayout } from 'echarts/features'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([
  BarChart,
  LineChart,
  MapChart,
  ScatterChart,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
  VisualMapComponent,
  LabelLayout,
  CanvasRenderer,
])

export { echarts }
export type OpcaoGrafico = echarts.EChartsCoreOption
