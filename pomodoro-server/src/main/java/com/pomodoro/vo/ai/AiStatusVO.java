package com.pomodoro.vo.ai;

import lombok.Data;

/**
 * AI 能力状态出参：供前端区分「未配置」与「已配置但暂无数据」两类文案
 */
@Data
public class AiStatusVO {

    /** 服务端是否配置了可用的 DeepSeek key */
    private boolean configured;
}
