package com.pomodoro.controller;

import com.pomodoro.common.Result;
import com.pomodoro.common.annotation.RateLimit;
import com.pomodoro.dto.ai.AskRequest;
import com.pomodoro.dto.ai.SplitTaskRequest;
import com.pomodoro.security.UserContext;
import com.pomodoro.service.AiAnalysisService;
import com.pomodoro.vo.ai.AskVO;
import com.pomodoro.vo.ai.AiStatusVO;
import com.pomodoro.vo.ai.DailyReportVO;
import com.pomodoro.vo.ai.GoldenHourVO;
import com.pomodoro.vo.ai.MonthlyReportVO;
import com.pomodoro.vo.ai.SplitTaskVO;
import com.pomodoro.vo.ai.WeeklyReportVO;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.time.LocalDate;

import static org.springframework.format.annotation.DateTimeFormat.ISO.DATE;

/**
 * AI 分析接口
 */
@RestController
@RequestMapping("/api/ai")
@RequiredArgsConstructor
public class AiController {

    private final AiAnalysisService aiAnalysisService;

    /**
     * 生成周报（默认本周）
     * <p>
     * statsOnly=true 只返回统计字段、跳过同步 chat：H5 周报页的 AI 文本走 SSE 流式接口，
     * 普通接口若再跑一次 chat 属于重复计费，且慢响应会把统计卡拖到流式文本之后才显示。
     */
    @GetMapping("/weekly-report")
    public Result<WeeklyReportVO> weeklyReport(@RequestParam(required = false) @DateTimeFormat(iso = DATE) LocalDate weekStart,
                                               @RequestParam(required = false, defaultValue = "false") boolean statsOnly) {
        return Result.success(aiAnalysisService.weeklyReport(UserContext.requireUserId(), weekStart, statsOnly));
    }

    /**
     * AI 能力状态：前端据此把「未配置」与「已配置但暂无数据/生成失败」拆成两类文案
     */
    @GetMapping("/status")
    public Result<AiStatusVO> status() {
        AiStatusVO vo = new AiStatusVO();
        vo.setConfigured(aiAnalysisService.isConfigured());
        return Result.success(vo);
    }

    /**
     * 流式生成周报（SSE）
     * <p>
     * 这里<b>不要</b>给 produces 加 charset：produces 参与内容协商，而前端发的是不带参数的
     * {@code Accept: text/event-stream}，带参数的可产出类型与之不匹配时可能直接 406，把流式
     * 周报打挂。中文编码由返回的 {@link com.pomodoro.common.Utf8SseEmitter} 通过响应头声明。
     */
    @GetMapping(value = "/weekly-report/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public SseEmitter streamWeeklyReport(@RequestParam(required = false) @DateTimeFormat(iso = DATE) LocalDate weekStart) {
        return aiAnalysisService.streamWeeklyReport(UserContext.requireUserId(), weekStart);
    }

    /**
     * 生成日报（默认今天）
     */
    @GetMapping("/daily-report")
    public Result<DailyReportVO> dailyReport(@RequestParam(required = false) @DateTimeFormat(iso = DATE) LocalDate date) {
        return Result.success(aiAnalysisService.dailyReport(UserContext.requireUserId(), date));
    }

    /**
     * 生成月报（默认当月）
     */
    @GetMapping("/monthly-report")
    public Result<MonthlyReportVO> monthlyReport(
            @RequestParam(required = false) Integer year,
            @RequestParam(required = false) Integer month) {
        return Result.success(aiAnalysisService.monthlyReport(UserContext.requireUserId(), year, month));
    }

    /**
     * 效率问答（RAG）
     */
    @PostMapping("/ask")
    // 实验10 防护 P6：自由文本问答是模型调用与成本入口，按 IP+方法固定窗口限流，超限返回 429
    @RateLimit(limit = 6, windowSeconds = 60)
    public Result<AskVO> ask(@Valid @RequestBody AskRequest request) {
        return Result.success(aiAnalysisService.ask(UserContext.requireUserId(), request.getQuestion()));
    }

    /**
     * AI 任务拆分
     */
    @PostMapping("/split-task")
    // 实验10 防护 P6：任务拆分同样触发模型调用，按 IP+方法限流，防止批量调用消耗额度
    @RateLimit(limit = 6, windowSeconds = 60)
    public Result<SplitTaskVO> splitTask(@Valid @RequestBody SplitTaskRequest request) {
        return Result.success(aiAnalysisService.splitTask(UserContext.requireUserId(), request.getTitle(), request.getDescription()));
    }

    /**
     * 黄金专注时段
     */
    @GetMapping("/golden-hours")
    public Result<GoldenHourVO> goldenHours() {
        return Result.success(aiAnalysisService.goldenHours(UserContext.requireUserId()));
    }
}
