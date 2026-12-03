import { TrainingDatasetPage } from "@/features/training-datasets/TrainingDatasetPage"
import { TrainingBuildListPage } from "@/features/training-datasets/builds/TrainingBuildListPage"
import { TrainingBuildDetailPage } from "@/features/training-datasets/builds/TrainingBuildDetailPage"
import { TimelinePage } from "@/features/timeline/TimelinePage"
import { CourseProcessPage } from "@/features/course-process/CourseProcessPage"
import { EvaluationPage } from "@/features/evaluation/EvaluationPage"
import { JobsPage, QualityPage } from "@/features/governance/OperationsPages"
import { LineagePage } from "@/features/lineage/LineagePage"
import { LearningPage } from "@/features/evolution/LearningPage"
import { CognitivePage } from "@/features/semantics/CognitivePage"
import { AssetPage } from "@/features/assets/AssetPage"
import { AssetDetailPage } from "@/features/assets/AssetDetailPage"
import { GirV2Page } from "@/features/governance/GirV2Page"
import { RulePackListPage } from "@/features/rule-catalog/RulePackListPage"
import { RuleLibraryPage } from "@/features/rule-catalog/RuleLibraryPage"
import { EvolutionPage } from "@/features/evolution/EvolutionPage"

import {
      createBrowserRouter,
      Link,
      Navigate,
      type RouteObject,
    } from "react-router-dom"
    
    import {
      LayoutDashboard,
      FolderKanban,
      Database,
      Table2,
      List,
      ListTree,
      ChartNoAxesCombined,
      BrainCircuit,
      Network,
      GitFork,
      FileCode2,
      Workflow,
      PlayCircle,
      ShieldCheck,
      GitBranch,
      PackageCheck,
      RefreshCw,
      FlaskConical,
      Settings,
      Activity,
      ArrowLeft,
      Construction,
      type LucideIcon,
    } from "lucide-react"
    
    import { AppLayout } from "@/layouts/AppLayout"
import { OntologyMappingPage } from "@/features/ontology/OntologyMappingPage"
import { ContextGraphPage } from "@/features/context-graph/ContextGraphPage"
import { MetadataPage } from "@/features/metadata/MetadataPage"
import { ProfilingPage } from "@/features/profiling/ProfilingPage"
import { DashboardPage } from "@/features/dashboard/DashboardPage"
import { ProjectsPage } from "@/features/projects/ProjectsPage"
import { ProjectDetailPage } from "@/features/projects/ProjectDetailPage"
import { DatasetsPage } from "@/features/datasets/DatasetsPage"
import { SettingsPage } from "@/features/settings/SettingsPage"
import { ModelSettingsPage } from "@/features/settings/ModelSettingsPage"
import { LlmUsagePage } from "@/features/settings/LlmUsagePage"

    // ==================================================
    // Route Types
    // ==================================================
    
    export type RouteGroup =
      | "workspace"
      | "data"
      | "intelligence"
      | "governance"
      | "quality"
      | "system"
    
    export type RouteStatus =
      | "available"
      | "partial"
      | "planned"
    
    export interface AppRoute {
      id: string
      path: string
      title: string
      titleEn: string
      description: string
      group: RouteGroup
      icon: LucideIcon
    
      // Backend capability status.
      // This does not indicate frontend completion.
      status: RouteStatus
      /** 不在侧栏展示（详情页等） */
      hidden?: boolean
    }
    
    export interface NavigationGroup {
      id: RouteGroup
      title: string
      titleEn: string
    }
    
    // ==================================================
    // Navigation Groups
    // ==================================================
    
    export const navigationGroups: NavigationGroup[] = [
      {
        id: "workspace",
        title: "工作空间",
        titleEn: "Workspace",
      },
      {
        id: "data",
        title: "数据基础",
        titleEn: "Data Foundation",
      },
      {
        id: "intelligence",
        title: "语义智能",
        titleEn: "Semantic Intelligence",
      },
      {
        id: "governance",
        title: "治理引擎",
        titleEn: "Governance Engine",
      },
      {
        id: "quality",
        title: "质量与演进",
        titleEn: "Quality & Evolution",
      },
      {
        id: "system",
        title: "系统管理",
        titleEn: "System",
      },
    ]
    
    // ==================================================
    // Application Route Registry
    // ==================================================
    
    export const appRoutes: AppRoute[] = [
      // ------------------------------------------------
      // Workspace
      // ------------------------------------------------
    
      {
        id: "dashboard",
        path: "/",
        title: "工作台",
        titleEn: "Workspace",
        description: "项目列表入口",
        group: "workspace",
        icon: LayoutDashboard,
        status: "available",
      },
      {
        id: "production",
        path: "/production",
        title: "数据生产工作台",
        titleEn: "Production Workspace",
        description: "已合并至工作台，保留重定向",
        group: "workspace",
        icon: Workflow,
        status: "available",
        hidden: true,
      },
      {
        id: "projects",
        path: "/projects",
        title: "项目管理",
        titleEn: "Projects",
        description: "已并入工作台，保留重定向",
        group: "workspace",
        icon: FolderKanban,
        status: "available",
        hidden: true,
      },
      {
        id: "project-detail",
        path: "/projects/:projectId",
        title: "项目详情",
        titleEn: "Project",
        description: "项目下的数据集与生产进度",
        group: "workspace",
        icon: FolderKanban,
        status: "available",
        hidden: true,
      },
    
      // ------------------------------------------------
      // Data Foundation
      // ------------------------------------------------
    
      {
        id: "sources",
        path: "/sources",
        title: "数据源",
        titleEn: "Data Sources",
        description: "管理数据接入与数据连接器",
        group: "data",
        icon: Database,
        status: "partial",
      },
      {
        id: "datasets",
        path: "/datasets",
        title: "数据集",
        titleEn: "Datasets",
        description: "管理数据集、数据快照与数据资产",
        group: "data",
        icon: Table2,
        status: "available",
      },
      {
        id: "metadata",
        path: "/metadata",
        title: "元数据",
        titleEn: "Metadata",
        description: "管理字段、数据类型与结构化元数据",
        group: "data",
        icon: ListTree,
        status: "partial",
      },
      {
        id: "profiling",
        path: "/profiling",
        title: "数据画像",
        titleEn: "Data Profiling",
        description: "分析字段类型、分布、缺失值及数据特征",
        group: "data",
        icon: ChartNoAxesCombined,
        status: "partial",
      },
    
      // ------------------------------------------------
      // Semantic Intelligence
      // ------------------------------------------------
    
      { id: "cognitive-v2", path: "/cognitive-v2", title: "智能语义工作台", titleEn: "LLM Ontology", description: "LLM 整表本体构建与字段映射审核", group: "intelligence", icon: BrainCircuit, status: "partial" },
      {
        id: "ontology",
        path: "/ontology",
        title: "本体映射",
        titleEn: "Ontology Mapping",
        description: "查看 LLM 整表草案中的字段→概念映射",
        group: "intelligence",
        icon: Network,
        status: "available",
      },
      {
        id: "context-graph",
        path: "/context-graph",
        title: "字段关系图谱",
        titleEn: "Field Context Graph",
        description: "分析字段上下文与字段之间的关联",
        group: "intelligence",
        icon: GitFork,
        status: "partial",
      },
    
      // ------------------------------------------------
      // Governance Engine
      // ------------------------------------------------
    
      {
        id: "rules",
        path: "/rules",
        title: "治理规则",
        titleEn: "Governance Rules",
        description: "治理规则列表与规则库（字段/概念如何处理）",
        group: "governance",
        icon: FileCode2,
        status: "available",
      },
      {
        id: "rule-library",
        path: "/rules/:packId",
        title: "规则库",
        titleEn: "Rule Library",
        description: "单条治理规则下的处理条目",
        group: "governance",
        icon: FileCode2,
        status: "available",
        // 详情页不进侧栏：由列表进入
        hidden: true,
      },

      {
        id: "timeline",
        path: "/timeline",
        title: "实体时间轴",
        titleEn: "Entity Timeline",
        description: "实体事件、观测与状态序列",
        group: "governance",
        icon: GitBranch,
        status: "partial",
      },
      {
        id: "course-process",
        path: "/course-process",
        title: "宽表病程预览",
        titleEn: "Course Process",
        description: "基线宽表同行日期列 → 事件轴与状态带（试验）",
        group: "governance",
        icon: FlaskConical,
        status: "partial",
      },
      {
        id: "gir-v2", path: "/gir-v2", title: "治理生产", titleEn: "Governance",
        description: "本体策略与审核映射驱动的治理计划", group: "governance", icon: Workflow, status: "partial",
      },
      {
        id: "jobs",
        path: "/jobs",
        title: "执行任务",
        titleEn: "Execution Jobs",
        description: "查看治理任务状态及执行结果",
        group: "governance",
        icon: PlayCircle,
        status: "partial",
      },

    
      // ------------------------------------------------
      // Quality & Evolution
      // ------------------------------------------------
    
      {
        id: "quality",
        path: "/quality",
        title: "质量评估",
        titleEn: "Data Quality",
        description: "分析治理结果与数据质量指标",
        group: "quality",
        icon: ShieldCheck,
        status: "partial",
      },
      {
        id: "lineage",
        path: "/lineage",
        title: "数据血缘",
        titleEn: "Data Lineage",
        description: "追踪数据来源、转换规则与处理过程",
        group: "quality",
        icon: GitBranch,
        status: "partial",
      },
      { id: "training-datasets", path: "/training-datasets", title: "训练数据集", titleEn: "Training Datasets", description: "训练数据工厂导出与 Dataset Analytics 分析（指标引擎）", group: "quality", icon: Table2, status: "partial" },
      { id: "training-builds", path: "/training-builds", title: "训练列表", titleEn: "Training Builds", description: "已构建训练集包、指标快照与下载", group: "quality", icon: List, status: "partial" },
      {
        id: "training-build-quality",
        path: "/training-builds/:buildId/quality",
        title: "质量指标",
        titleEn: "Training Build Quality",
        description: "单条已构建训练集的质量与缺失分析",
        group: "quality",
        icon: List,
        status: "partial",
        hidden: true,
      },
      {
        id: "training-build-detail",
        path: "/training-builds/:buildId",
        title: "训练集详情",
        titleEn: "Training Build Detail",
        description: "单条已构建训练集的规模与配置",
        group: "quality",
        icon: List,
        status: "partial",
        hidden: true,
      },
      {
        id: "exports",
        path: "/exports",
        title: "数据资产中心",
        titleEn: "Data Publishing",
        description: "发布治理后的高质量数据集",
        group: "quality",
        icon: PackageCheck,
        status: "partial",
      },
      {
        id: "export-detail",
        path: "/exports/:assetId",
        title: "资产详情",
        titleEn: "Asset Detail",
        description: "单条数据资产结构与来源",
        group: "quality",
        icon: PackageCheck,
        status: "partial",
        hidden: true,
      },
      { id: "learning-factory", path: "/learning-factory", title: "持续学习工厂", titleEn: "Learning Factory", description: "训练样本与可信知识回流", group: "quality", icon: BrainCircuit, status: "partial" },
      {
        id: "evolution",
        path: "/evolution",
        title: "知识演进",
        titleEn: "Knowledge Evolution",
        description: "管理人工反馈、知识复用与本体演进建议",
        group: "quality",
        icon: RefreshCw,
        status: "partial",
      },
      {
        id: "benchmarks",
        path: "/benchmarks",
        title: "算法评估中心",
        titleEn: "Algorithm Evaluation",
        description: "生产算法效果、运行性能与错误诊断",
        group: "quality",
        icon: FlaskConical,
        status: "partial",
      },
    
      // ------------------------------------------------
      // System
      // ------------------------------------------------
    
      {
        id: "settings",
        path: "/settings",
        title: "系统设置",
        titleEn: "Settings",
        description: "管理系统配置、模型服务及 KEE 接入",
        group: "system",
        icon: Settings,
        status: "available",
      },
      {
        id: "settings-models",
        path: "/settings/models",
        title: "模型设置",
        titleEn: "Model Settings",
        description: "选择模型 Provider 并配置 API Key",
        group: "system",
        icon: BrainCircuit,
        status: "available",
      },
      {
        id: "settings-llm-usage",
        path: "/settings/llm-usage",
        title: "模型用量",
        titleEn: "LLM Usage",
        description: "查看大模型调用 Token 消耗与汇总",
        group: "system",
        icon: Activity,
        status: "available",
      },
    ]
    
    // ==================================================
    // Route Utilities
    // ==================================================
    
    export function getRouteById(
      id: string
    ): AppRoute | undefined {
      return appRoutes.find((route) => route.id === id)
    }
    
    export function getRouteByPath(
      pathname: string
    ): AppRoute | undefined {
      const normalizedPath =
        pathname.replace(/\/+$/, "") || "/"

      const exact = appRoutes.find(
        (route) => route.path === normalizedPath
      )
      if (exact) return exact

      // 参数路由：/rules/:packId 等
      const parametric = appRoutes
        .filter((route) => route.path.includes(":"))
        .sort((a, b) => b.path.length - a.path.length)
      for (const route of parametric) {
        const pattern = route.path
          .split("/")
          .map((seg) => (seg.startsWith(":") ? "[^/]+" : seg.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")))
          .join("/")
        if (new RegExp(`^${pattern}$`).test(normalizedPath)) return route
      }
      return undefined
    }
    
    export function getRoutesByGroup(
      group: RouteGroup
    ): AppRoute[] {
      return appRoutes.filter(
        (route) => route.group === group
      )
    }
    
    // ==================================================
    // Temporary Route Components
    // ==================================================
    
    function RoutePlaceholder({
      route,
    }: {
      route: AppRoute
    }) {
      const Icon = route.icon
    
      return (
        <section className="flex min-h-[400px] flex-col items-center justify-center px-6 py-12 text-center">
          <div className="mb-5 flex size-12 items-center justify-center rounded-lg border border-border bg-muted">
            <Icon
              size={22}
              strokeWidth={1.5}
              aria-hidden="true"
            />
          </div>
    
          <p className="mb-2 text-xs uppercase tracking-widest text-muted-foreground">
            {route.titleEn}
          </p>
    
          <h1 className="text-2xl font-semibold tracking-tight">
            {route.title}
          </h1>
    
          <p className="mt-3 max-w-md text-sm text-muted-foreground">
            {route.description}
          </p>
    
          <div className="mt-6 inline-flex items-center gap-2 rounded-md border border-border px-3 py-2 text-xs text-muted-foreground">
            <Construction
              size={14}
              aria-hidden="true"
            />
            页面尚未实现
          </div>
        </section>
      )
    }
    

    
    function NotFoundPage() {
      return (
        <section className="flex min-h-[400px] flex-col items-center justify-center gap-4 px-6 text-center">
          <p className="font-mono text-sm text-muted-foreground">
            ERROR / 404
          </p>
    
          <h1 className="text-3xl font-semibold">
            页面不存在
          </h1>
    
          <p className="text-sm text-muted-foreground">
            当前访问的工作空间不存在。
          </p>
    
          <Link
            to="/"
            className="mt-3 inline-flex items-center gap-2 rounded-md border border-border px-4 py-2 text-sm hover:bg-accent"
          >
            <ArrowLeft
              size={14}
              aria-hidden="true"
            />
            返回工作台
          </Link>
        </section>
      )
    }
    
    // ==================================================
    // Route Configuration
    // ==================================================

    function routeElement(route: AppRoute) {
      switch (route.id) {
        case "production": return <Navigate to="/" replace />
        case "dashboard": return <DashboardPage />
        case "projects": return <ProjectsPage />
        case "project-detail": return <ProjectDetailPage />
        case "datasets": return <DatasetsPage />
        case "metadata": return <MetadataPage />
        case "profiling": return <ProfilingPage />
        case "context-graph": return <ContextGraphPage />
        case "learning-factory": return <LearningPage />
        case "evolution": return <EvolutionPage />
        case "cognitive-v2": return <CognitivePage />
        case "ontology": return <OntologyMappingPage />
        case "jobs": return <JobsPage />
        case "benchmarks": return <EvaluationPage />
        case "quality": return <QualityPage />
        case "lineage": return <LineagePage />
        case "exports": return <AssetPage />
        case "export-detail": return <AssetDetailPage />
        case "training-datasets": return <TrainingDatasetPage />
        case "training-builds": return <TrainingBuildListPage />
        case "training-build-detail": return <TrainingBuildDetailPage mode="detail" />
        case "training-build-quality": return <TrainingBuildDetailPage mode="quality" />
        case "timeline": return <TimelinePage />
        case "course-process": return <CourseProcessPage />
        case "gir-v2": return <GirV2Page />
        case "rules": return <RulePackListPage />
        case "rule-library": return <RuleLibraryPage />
        case "settings": return <SettingsPage />
        case "settings-models": return <ModelSettingsPage />
        case "settings-llm-usage": return <LlmUsagePage />
        default: return <RoutePlaceholder route={route} />
      }
    }
    
    const children: RouteObject[] = appRoutes.map(
      (route): RouteObject => {
        if (route.path === "/") {
          return {
            id: route.id,
            index: true,
            element: routeElement(route),
          }
        }
    
        return {
          id: route.id,
          path: route.path.slice(1),
          element: routeElement(route),
        }
      }
    )
    
    children.push({
      id: "not-found",
      path: "*",
      element: <NotFoundPage />,
    })
    
    // ==================================================
    // Application Router
    // ==================================================
    
    export const router = createBrowserRouter([
      {
        id: "root",
        path: "/",
        element: <AppLayout />,
        children,
      },
    ])
    