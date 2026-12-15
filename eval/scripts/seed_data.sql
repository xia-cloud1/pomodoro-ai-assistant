-- =====================================================================
-- 实验9 评测数据夹具（幂等，可重复执行）
-- 账号：test_ai_001（sys_user.id = 391），仅清理并重建该评测账号的业务数据，
--       不影响其他用户。所有日期相对执行日 CURDATE() 动态生成，保证任意日期
--       重跑都能得到“本周 5 完成 / 1 中断 / 135 分钟、近 30 天时段集中”的同一快照。
-- 执行：
--   "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -uroot -p123456 ^
--     --default-character-set=utf8mb4 pomodoro < eval/scripts/seed_data.sql
-- =====================================================================
SET NAMES utf8mb4;
SET @uid = 391;

-- 1) 清理评测账号旧夹具（先明细后父表）
DELETE FROM pomodoro_record WHERE user_id = @uid;
DELETE FROM daily_stat      WHERE user_id = @uid;
DELETE FROM energy_log      WHERE user_id = @uid;
DELETE FROM goal            WHERE user_id = @uid;
DELETE FROM task            WHERE user_id = @uid;

-- 2) 三个固定任务
INSERT INTO task (user_id, parent_id, title, description, quadrant, status,
                  estimated_pomodoros, actual_pomodoros, repeat_type, streak_count,
                  is_deleted, created_at, updated_at)
VALUES
 (@uid, NULL, '毕业论文文献综述', '检索并阅读近五年相关文献，整理综述框架', 1, 0, 8, 0, 'NONE', 0, 0, NOW(), NOW()),
 (@uid, NULL, 'Java后端项目重构', '拆分 AI 服务模块并补充评测脚本',           2, 0, 6, 0, 'NONE', 0, 0, NOW(), NOW()),
 (@uid, NULL, '英语六级听力训练', '每天精听一套真题并跟读',                     3, 0, 4, 0, 'NONE', 0, 0, NOW(), NOW());

SET @t1 = (SELECT id FROM task WHERE user_id = @uid AND title = '毕业论文文献综述' LIMIT 1);
SET @t2 = (SELECT id FROM task WHERE user_id = @uid AND title = 'Java后端项目重构'  LIMIT 1);
SET @t3 = (SELECT id FROM task WHERE user_id = @uid AND title = '英语六级听力训练' LIMIT 1);

-- 3) 番茄明细：本周一(M)与今天(T)构成稳定的 5 完成 / 1 中断 / 135 分钟；
--    T-8 固定 2 完成 / 50 分钟供日报断言；其余分布在近 30 天，制造黄金时段块。
INSERT INTO pomodoro_record
 (user_id, task_id, start_time, duration, status, interrupt_reason, created_at)
VALUES
 -- 本周一 M（本周组）
 (@uid, @t1, TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL WEEKDAY(CURDATE()) DAY), '09:00:00'), 1500, 'COMPLETED',   NULL,           NOW()),
 (@uid, @t1, TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL WEEKDAY(CURDATE()) DAY), '10:00:00'), 1500, 'COMPLETED',   NULL,           NOW()),
 (@uid, @t2, TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL WEEKDAY(CURDATE()) DAY), '14:00:00'), 1500, 'COMPLETED',   NULL,           NOW()),
 (@uid, @t2, TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL WEEKDAY(CURDATE()) DAY), '16:00:00'),  600, 'INTERRUPTED', '被消息打断',   NOW()),
 -- 今天 T（本周组）
 (@uid, @t1, TIMESTAMP(CURDATE(), '09:30:00'), 1500, 'COMPLETED', NULL, NOW()),
 (@uid, @t3, TIMESTAMP(CURDATE(), '15:00:00'), 1500, 'COMPLETED', NULL, NOW()),
 -- T-8（日报固定断言日：2 完成 / 50 分钟）
 (@uid, @t1, TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL 8 DAY),  '09:00:00'), 1500, 'COMPLETED', NULL, NOW()),
 (@uid, @t2, TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL 8 DAY),  '10:30:00'), 1500, 'COMPLETED', NULL, NOW()),
 -- T-10
 (@uid, @t3, TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL 10 DAY), '09:30:00'), 1500, 'COMPLETED', NULL, NOW()),
 (@uid, @t2, TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL 10 DAY), '14:00:00'), 1500, 'COMPLETED', NULL, NOW()),
 -- T-14（晚间高效块 20-21 点）
 (@uid, @t1, TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL 14 DAY), '20:00:00'), 1500, 'COMPLETED', NULL, NOW()),
 (@uid, @t3, TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL 14 DAY), '21:00:00'), 1500, 'COMPLETED', NULL, NOW()),
 -- T-20
 (@uid, @t2, TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL 20 DAY), '10:00:00'), 1500, 'COMPLETED', NULL, NOW()),
 (@uid, @t1, TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL 20 DAY), '15:30:00'), 1500, 'COMPLETED', NULL, NOW()),
 -- T-28
 (@uid, @t1, TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL 28 DAY), '09:00:00'), 1500, 'COMPLETED', NULL, NOW()),
 (@uid, @t2, TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL 28 DAY), '11:00:00'),  900, 'INTERRUPTED', '临时会议', NOW());

-- 4) 由明细聚合 daily_stat（口径对齐 DailyStatServiceImpl.compute / FocusScoreUtil）
INSERT INTO daily_stat
 (user_id, stat_date, total_pomodoros, total_minutes, completed_count, interrupted_count,
  max_focus_minutes, avg_focus_minutes, focus_score, created_at, updated_at)
SELECT user_id, d, total, minutes, c, i, maxm, avg_m,
       CASE WHEN c = 0 THEN 0
            ELSE ROUND(100 * (0.5 * c / (c + i)
                              + 0.3 * LEAST(avg_m / 25.0, 1)
                              + 0.2 * LEAST(c / 8.0, 1)))
       END AS focus_score,
       NOW(), NOW()
FROM (
  SELECT user_id, DATE(start_time) AS d,
         COUNT(*) AS total,
         ROUND(SUM(duration) / 60.0) AS minutes,
         SUM(CASE WHEN status = 'COMPLETED'   THEN 1 ELSE 0 END) AS c,
         SUM(CASE WHEN status = 'INTERRUPTED' THEN 1 ELSE 0 END) AS i,
         ROUND(MAX(CASE WHEN status = 'COMPLETED' THEN duration ELSE 0 END) / 60.0) AS maxm,
         ROUND(SUM(duration) / 60.0 / COUNT(*)) AS avg_m
  FROM pomodoro_record
  WHERE user_id = @uid
  GROUP BY user_id, DATE(start_time)
) x;

-- 5) 本周目标（周一为 week_start，目标 8；达成数由 GoalService 实时统计为 5 → 63%）
INSERT INTO goal (user_id, week_start, target_pomodoros, achieved_pomodoros, created_at, updated_at)
VALUES (@uid, DATE_SUB(CURDATE(), INTERVAL WEEKDAY(CURDATE()) DAY), 8, 5, NOW(), NOW());

-- 6) 精力自评（T-8 供日报断言 energyLevel=4）
INSERT INTO energy_log (user_id, log_date, energy_level, mood, note, created_at)
VALUES
 (@uid, DATE_SUB(CURDATE(), INTERVAL 8 DAY),  4, '专注', '上午完成文献综述，状态好', NOW()),
 (@uid, CURDATE(),                              3, '一般', '下午略困，靠番茄钟维持',   NOW()),
 (@uid, DATE_SUB(CURDATE(), INTERVAL 14 DAY),  5, '高效', '晚上连续完成两个番茄',     NOW());

-- 7) 校验输出（执行后人工核对）
SELECT '本周明细' AS section,
       SUM(CASE WHEN status='COMPLETED' THEN 1 ELSE 0 END) AS completed,
       SUM(CASE WHEN status='INTERRUPTED' THEN 1 ELSE 0 END) AS interrupted,
       ROUND(SUM(duration)/60.0) AS minutes
FROM pomodoro_record
WHERE user_id=@uid
  AND start_time >= TIMESTAMP(DATE_SUB(CURDATE(), INTERVAL WEEKDAY(CURDATE()) DAY),'00:00:00')
  AND start_time <  DATE_ADD(DATE_SUB(CURDATE(), INTERVAL WEEKDAY(CURDATE()) DAY), INTERVAL 7 DAY);
SELECT stat_date, completed_count, interrupted_count, total_minutes, focus_score
FROM daily_stat WHERE user_id=@uid ORDER BY stat_date;
