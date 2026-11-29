// WINNING Shipping AI - Pages Function: /api/chat
// v5.0 — 思考引擎集成：结构化船舶数据 → 意图分析 → 思维链交付

import {
  REGULATIONS_SYSTEM_PROMPT,
  SYSTEM_SYSTEM_PROMPT,
  TECH_SYSTEM_PROMPT,
  SHIP_SYSTEM_PROMPT
} from './_system_prompts.js';
import { querySurveyKnowledge, getAlertSummary } from './_survey_knowledge.js';
import { parseDept, loadDeptData } from './_dept.js';
import { buildFleetStatAnswer } from './_fleet_stats.js';
import { extractShipName, hasFleetScope } from './_fleet_stats.js';
import { autoSearchKnowledge, buildPscPrepChecklist, searchImoConventions, searchImoUpdates, searchOfficialSources, searchQuickRef, searchRegsAllKnowledge, searchRegulationsKnowledge, searchFullTextShards, searchHighfreqRef, matchDefectRegulations } from './_knowledge.js';
import { searchFleetKnowledge } from './_fleet_data.js';
import { logToKV } from './_logger.js';
import { analyzeIntent, buildThinkingContext } from './_thinking_engine.js';
import { queryMemory, injectMemoryPrompt, logQuery } from './memory/_memory_core.js';

// ====== AI 调用配置 ======
const DEEPSEEK_BASE = 'https://api.deepseek.com/v1';
const DEEPSEEK_MODEL_TEXT = 'deepseek-chat';
const DEEPSEEK_MODEL_VISION = 'deepseek-v4-flash-vision-exp';  // 2026-08-23 DeepSeek 官方多模态视觉模型
const APIYI_BASE = 'https://api.apiyi.com/v1';
const APIYI_MODEL_VISION = 'gpt-4o-2024-11-20';
const APIYI_MODEL_TEXT = 'gpt-4o-mini-2024-07-18';

const CORS_HEADERS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type',
};

const SYSTEM_PROMPTS = {
  'regulations': REGULATIONS_SYSTEM_PROMPT,
  'systems': SYSTEM_SYSTEM_PROMPT,
  'tech': TECH_SYSTEM_PROMPT,
  'ships': SHIP_SYSTEM_PROMPT
};

export async function onRequest(context) {
  const { request, env } = context;
  const ctx = context;   // ctx.waitUntil 用于异步日志（原代码用 ctx 但从未定义）

  if (request.method === 'OPTIONS') {
    return new Response(null, { headers: CORS_HEADERS });
  }

  if (request.method !== 'POST') {
    return new Response('Method Not Allowed', { status: 405, headers: CORS_HEADERS });
  }

  try {
    const body = await request.json();
    const { message, module = 'regulations', imageUrl, ocrText, history = [], context: clientContext } = body;

    const hasImage = !!imageUrl && (imageUrl.startsWith('data:image') || imageUrl.startsWith('http'));
    // 图片过大/异常拦截：dataURL base64 超 4MB 直接拒绝（大图曾致 Worker 1101 崩溃）
    if (hasImage && imageUrl.startsWith('data:') && imageUrl.length > 4200000) {
      return new Response(JSON.stringify({ reply: '⚠️ 图片文件过大（超过约3MB），无法处理。请压缩图片或上传扫描件时确保清晰度适中后重试。', model: 'error' }), { headers: { 'Content-Type': 'application/json', ...CORS_HEADERS } });
    }
    const apiYiKey = env.APIYI_API_KEY_ENV;

    // ====== 思考引擎：检测前端传来的结构化数据 ======
    let isThinkingMode = false;
    let awareData = null;
    
    if (module === 'ships' && clientContext && typeof clientContext === 'string') {
      try {
        const parsed = JSON.parse(clientContext);
        if (parsed && (parsed.type === 'ship_query' || (parsed.ship && parsed.params))) {
          isThinkingMode = true;
          awareData = parsed;
        }
      } catch (e) {
        // 不是JSON，正常字符串处理
      }
    }

    // ====== Knowledge Base Search ======
    let kbContext = '';
    let ragUsed = false;
    // 2026-08-29：上传文件（PSC报告等）解析场景标记（顶层定义，供各分支复用）
    const isFileUploadParse = /以下是(文件|扫描件PDF)/.test(message);
    let quickAnswer = null;  // PSC 速查命中内容（强制原样输出）
    // 2026-09-15：部门范围识别提到外层（原声明在 ships 分支块级作用域内，导致下方 Survey 预警注入引用 dept/deptMap 时 ReferenceError 被 try/catch 吞掉，预警摘要从未注入）
    const dept = parseDept(message);
    let deptMap = null;
    if (dept) {
      try {
        deptMap = await loadDeptData(request);
      } catch (e) {
        console.error('[Dept] load failed:', e.message);
      }
    }

    // ====== 2026-09-15：船队统计类问题 → 后端真算直答（照 PSC 速查直返模式，杜绝计数幻觉） ======
    // 命中统计意图（船队总数/部门船数/船级社船数/预警数量）→ 后端从数据文件实时统计并模板化返回，
    // 不经模型、模型无法改动数字；未命中的普通法规/体系/单船查询路径完全不变。
    if (!hasImage && !isThinkingMode) {
      try {
        const statAnswer = await buildFleetStatAnswer(request, message, module);
        if (statAnswer) {
          return new Response(JSON.stringify({
            reply: statAnswer.reply,
            model: 'fleet-stats',
            source: statAnswer.source
          }), { headers: { 'Content-Type': 'application/json', ...CORS_HEADERS } });
        }
      } catch (e) {
        console.error('[FleetStats] direct answer failed:', e.message);
      }
    }

    if (isThinkingMode && awareData) {
      // 思考引擎模式：前端已分析结构数据，Worker侧再补充后端权威检索（参数库 + Survey Status + PSC 风险）
      const intent = analyzeIntent(awareData, message);
      kbContext = buildThinkingContext(awareData, intent);
      try {
        // 2026-08-25：证书/检验信息以最新 Survey Status 知识库为准（前端 OCR 旧证书库已停用），按船名注入权威明细
        if (awareData && awareData.ship) {
          const shipSurvey = querySurveyKnowledge(String(awareData.ship));
          if (shipSurvey) kbContext += '\n\n' + shipSurvey;
        }
        const fleetCtx = await searchFleetKnowledge(message, request);
        if (fleetCtx) kbContext += '\n\n' + fleetCtx;
      } catch (e) {
        console.error('[Fleet] thinking-mode search failed:', e.message);
      }
      ragUsed = true;
    } else if (clientContext && typeof clientContext === 'string' && clientContext.length > 0) {
      kbContext = clientContext;
      ragUsed = true;
      // 2026-08-29：上传文件（PSC报告等）解析场景跳过检索——检索词就是报告内容，会把模型引向法规条文而非解析文档
      if (module === 'regulations' && !isFileUploadParse) {
        // ⭐ 速查库最优先（权威答案，防 AI 编造）：命中时直接模板化返回（可靠优先，不依赖模型遵循）
        try {
          const quickInfo = await searchQuickRef(request, message);
          if (quickInfo) {
            // 2026-08-30：速查命中同样附加对症条款原文（DNV Ask AI 风格：检查要点 + 条款原文 + 来源可溯）
            let quickExtra = '';
            try {
              const hits = await searchFullTextShards(request, message, 2);
              if (hits.length) {
                const secs = hits.map(h => `【${h.title}】\n${(h.text || '').slice(0, 1100)}`);
                quickExtra = '\n\n---\n\n【📖 相关法规原文（对症条款·来源可溯，请与官方原文核对）】\n\n' + secs.join('\n\n---\n\n');
              }
            } catch (e) { console.error('[QuickRef] clause attach failed:', e.message); }
            return new Response(JSON.stringify({
              reply: quickInfo + quickExtra + '\n\n⚠️ 以上为 PSC 高频速查权威内容（人工精编，基于 SOLAS 2024 原文，来源可溯）。如需针对特定船型/船队的补充分析或实操建议，请继续追问。',
              model: 'quickref-knowledge',
              source: 'PSC速查库'
            }), { headers: { 'Content-Type': 'application/json', ...CORS_HEADERS } });
          }
          // 2026-08-29：全类别高频速查库（10大类47项，检查要点+条款依据）
          try {
            const hf = await searchHighfreqRef(request, message);
            if (hf) {
              // 2026-08-30：附加对症条款原文（修复原版只给条款号不给原文的问题）
              let hfExtra = '';
              try {
                const hits = await searchFullTextShards(request, message, 2);
                if (hits.length) {
                  const secs = hits.map(h => `【${h.title}】\n${(h.text || '').slice(0, 1100)}`);
                  hfExtra = '\n\n---\n\n【📖 相关法规原文（对症条款·来源可溯，请与官方原文核对）】\n\n' + secs.join('\n\n---\n\n');
                }
              } catch (e) { console.error('[Highfreq] clause attach failed:', e.message); }
              return new Response(JSON.stringify({
                reply: hf + hfExtra + '\n\n⚠️ 以上为 WINNING 船队 PSC 高频检查速查（人工精编·基于 SOLAS/MARPOL/LSA/FSS/MLC/ISM/BWM 原文）。如需针对特定船型的详细条款原文，请继续追问。',
                model: 'highfreq-quickref',
                source: 'PSC高频速查库'
              }), { headers: { 'Content-Type': 'application/json', ...CORS_HEADERS } });
            }
          } catch (e) { console.error('[Highfreq] search failed:', e.message); }
        } catch (e) { console.error('[Regs] quickref search failed:', e.message); }
        try {
          const regKb = await autoSearchKnowledge('regulations', message, request);
          if (regKb) kbContext += '\n\n' + regKb;
        } catch (e) { console.error('[Regs] kb search failed:', e.message); }
        try {
          const regsAll = await searchRegsAllKnowledge(request, message);
          if (regsAll) kbContext += '\n\n' + regsAll;
        } catch (e) { console.error('[Regs] regsAll search failed:', e.message); }
        try {
          const updInfo = await searchImoUpdates(request, message);
          if (updInfo) kbContext += '\n\n' + updInfo;
        } catch (e) { console.error('[Regs] imo updates failed:', e.message); }
        try {
          const imoInfo = await searchImoConventions(request, message);
          if (imoInfo) kbContext += '\n\n' + imoInfo;
        } catch (e) { console.error('[Regs] imo search failed:', e.message); }
        try {
          const offInfo = await searchOfficialSources(request, message);
          if (offInfo) kbContext += '\n\n' + offInfo;
        } catch (e) { console.error('[Regs] official search failed:', e.message); }
      }
    } else if (module === 'ships') {
      // 多源检索（合并）：Survey 检验证书 + 参数库(GT/DWT/主机) + TMOU PSC 风险档案
      // 2026-09-05：部门范围识别（二部/一部/…），ship 查询按部门过滤
      let deptNote = '';
      if (dept) {
        const cnt = (deptMap && deptMap[dept]) ? deptMap[dept].length : 0;
        deptNote = cnt > 0
          ? `【部门范围：${dept}，已配置 ${cnt} 艘】只回答属于${dept}的船舶；知识库中未列入${dept}名单的船不属于${dept}，禁止当作${dept}的船回答。`
          : `【提示】${dept} 船队归属尚未配置（当前仅"二部"已配置 19 艘），以下为全船队内容，注意甄别并提醒用户可补充配置。`;
      }
      const parts = [];
      if (deptNote) parts.push(deptNote);
      // 🚢 PSC 检查前准备清单（2026-08-23）：识别"PSC准备/检查注意"意图
      const pscPrepPats = /(PSC\s*(检查|准备|注意|要点|风险|注意什么)|检查前准备|检查准备|进港.*检查|检查.*注意|准备.*PSC)/i;
      if (pscPrepPats.test(message)) {
        try {
          const prep = await buildPscPrepChecklist(request, message);
          if (prep) parts.push('【🚢 PSC 检查前准备清单】\n' + prep);
        } catch (e) { console.error('[PscPrep] failed:', e.message); }
      }
            const surveyResult = querySurveyKnowledge(message, dept, deptMap);
      if (surveyResult) parts.push(surveyResult);
      try {
        const fleetCtx = await searchFleetKnowledge(message, request);
        if (fleetCtx) parts.push(fleetCtx);
      } catch (e) {
        console.error('[Fleet] search failed:', e.message);
      }
      if (parts.length === 0) {
        const kb = await autoSearchKnowledge(module, message, request);
        if (kb) parts.push(kb);
      }
      kbContext = parts.join('\n\n');
      ragUsed = !!kbContext;
    } else {
      // 2026-08-29：PSC报告上传解析 → 模型只负责解析缺陷，条款由后端硬附加（防模型编造条款号）
      if (module === 'regulations' && isFileUploadParse) {
        try {
          const hf = await searchHighfreqRef(request, message);
          if (hf) kbContext = hf;  // 缺陷设备命中高频速查：注入检查要点
        } catch (e) { /* 忽略 */ }
        ragUsed = !!kbContext;
      } else {
        // 2026-08-29：普通法规提问先查高频速查库（命中→注入检查要点，防模型编造条款号）
        try {
          const hf = await searchHighfreqRef(request, message);
          if (hf) {
            kbContext = hf;
            ragUsed = true;
          }
        } catch (e) { /* 忽略 */ }
        if (!ragUsed) {
          kbContext = await autoSearchKnowledge(module, message, request);
          ragUsed = !!kbContext;
        }
      }
    }

    // ====== Build messages ======
    let systemContent = SYSTEM_PROMPTS[module] || REGULATIONS_SYSTEM_PROMPT;

    // ====== 2026-08-29：注入服务器当前日期（杜绝模型凭训练数据印象计算剩余/过期天数） ======
    try {
      const _now = new Date();
      const _pad = (n) => String(n).padStart(2, '0');
      const _today = `${_now.getFullYear()}-${_pad(_now.getMonth() + 1)}-${_pad(_now.getDate())}`;
      const _week = ['日', '一', '二', '三', '四', '五', '六'][_now.getDay()];
      systemContent = `【📅 当前日期】今天是 ${_today}（星期${_week}）。\n所有“剩余天数/已过期/即将到期/还有多久”的计算**必须基于这个日期**，禁止凭印象或训练数据估算。\n\n` + systemContent;
    } catch (e) {
      console.error('[Date] inject failed:', e.message);
    }

    // ====== Memory System: inject digested long-term memory ======
    let memoryEntries = [];
    if (env && env.DB) {
      try {
        memoryEntries = await queryMemory(env.DB, message, module);
      } catch (e) {
        console.error('[Memory] query failed:', e.message);
      }
    }
    if (memoryEntries.length > 0) {
      systemContent = injectMemoryPrompt(systemContent, memoryEntries);
    }

    // ====== Survey Alert Summary for ships module ======
    // 2026-09-15：三种情形裁定（防串船）——
    //   ① 消息含明确船名        → 只注入该船预警（无预警则不注入）
    //   ② 无船名但明确全队/部门语境（全船队/哪些船/二部）→ 注入全队或该部门汇总
    //   ③ 完全无法判定对象      → 不注入（宁缺勿串）
    if (module === 'ships') {
      try {
        // 2026-08-25 修复：单船查询只注入该船预警（全局预警注入导致模型把其他船的过期项串到查询船，如FAITH问出JOY/FRIA的日期）
        const queryShip = (isThinkingMode && awareData && awareData.ship) ? awareData.ship : extractShipName(message);
        const fleetScope = hasFleetScope(message) || !!dept;
        if (queryShip || fleetScope) {
          // 2026-09-15：改为只读站点权威文件 data/survey_alerts.json（单一口径源）；
          // 返回 '' = 无预警；返回 null = 预警数据不可用（不注入、不硬造、不抛错）。
          const alerts = await getAlertSummary(queryShip, dept, deptMap, request);
          if (alerts) {
            systemContent += '\n\n【📊 当前检验与证书预警状态】\n' + alerts;
          } else if (alerts === null) {
            console.error('[Survey] 预警数据不可用（data/survey_alerts.json 未加载），本次不注入预警摘要');
          }
        }
      } catch (e) {
        console.error('[Survey] alert summary failed:', e.message);
      }
    }

    if (ragUsed && kbContext) {
      if (isThinkingMode) {
        systemContent += '\n\n【⚠️ 知识库约束】以下用户消息开头包含【思考引擎】预分析的结构化数据，请严格基于该数据分析后回答。原文中不存在的信息回复"未找到"。回答末尾加"以上信息来自WINNING知识库"。';
      } else {
        systemContent += '\n\n【⚠️ 知识库约束】用户消息开头已包含知识库原文。必须严格基于该结果回答，不添加原文中没有的信息。没有的信息回答"未找到"。';
      }
    }

    // 🚨 速查命中强制指令（2026-08-23）：速查条目=标准答案，必须原样输出其【速查：】段内容
    if (quickAnswer) {
      systemContent += '\n\n【🚨 强制指令】用户消息中的【PSC 高频速查】段是标准答案，必须：\n1. 原样完整输出该段中每个「速查：」条目的答案内容（从问号到来源标注之间的全部文字），作为回答主体；\n2. 禁止修改其中的任何周期/数值/条款号（如不得把"每5年"改成"每年"，不得把"释放钩不脱钩"改成"必须脱钩"）；\n3. 速查内容输出后，再补充一段 WINNING 船队适用性分析和实操建议；\n4. 末尾保留免责声明。';
    }

    const systemMsg = { role: 'system', content: systemContent };
    const historyMsgs = (history || []).slice(-10);
    const messages = [systemMsg, ...historyMsgs];

    // User message
    let userMsg;
    if (hasImage && apiYiKey) {
      // 图片 + 法规/体系知识库上下文合并（2026-08-23 修复：图片请求也注入检索结果）+ OCR 文字层
      const textPart = (ragUsed && kbContext ? kbContext + '\n\n[用户问题]\n' : '') + message;
      const ocrPart = ocrText ? '\n\n【图片OCR文字，供引用原文条款】\n' + String(ocrText).substring(0, 3000) : '';
      userMsg = {
        role: 'user',
        content: [
          { type: 'image_url', image_url: { url: imageUrl } },
          { type: 'text', text: textPart + ocrPart }
        ]
      };
    } else if (ragUsed && kbContext) {
      userMsg = { role: 'user', content: kbContext + '\n\n[用户问题]\n' + message };
    } else {
      userMsg = { role: 'user', content: message };
    }
    messages.push(userMsg);

    // ====== Call AI ======
    // 2026-08-23 策略：无图→DeepSeek(省钱无限)；有图→APIYI vision(必须)；APIYI 失败自动回退 DeepSeek
    let response;
    let apiUsed;

    if (hasImage) {
      // 2026-08-23 策略：图片优先 DeepSeek V4-Flash-Vision（官方多模态，便宜），失败回退 APIYI GPT-4o
      const dsKey = env.DEEPSEEK_API_KEY_ENV || '';
      let dsVisionOk = false;
      if (dsKey) {
        try {
          const dsResp = await fetch(`${DEEPSEEK_BASE}/chat/completions`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${dsKey}` },
            body: JSON.stringify({
              model: DEEPSEEK_MODEL_VISION,
              messages,
              temperature: 0.2,
              max_tokens: 4096,
              stream: false
            }),
            signal: AbortSignal.timeout(18000)
          });
          if (dsResp.ok) {
            apiUsed = 'DeepSeek Vision';
            response = dsResp;
            dsVisionOk = true;
          } else {
            const errText = await dsResp.text().catch(() => '');
            console.error('[DeepSeek vision failed]', dsResp.status, errText.substring(0, 200));
          }
        } catch (e) { console.error('[DeepSeek vision error]', e.message); }
      }
      if (!dsVisionOk && apiYiKey) {
        apiUsed = 'API易 GPT-4o';
        try {
          response = await fetch(`${APIYI_BASE}/chat/completions`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${apiYiKey}` },
            body: JSON.stringify({
              model: APIYI_MODEL_VISION,
              messages,
              temperature: 0.2,
              max_tokens: 4096,
              stream: false
            }),
            signal: AbortSignal.timeout(8000)
          });
          if (!response.ok) {
            const errText = await response.text().catch(() => '');
            console.error('[APIYI vision failed]', response.status, errText.substring(0, 200));
            return new Response(JSON.stringify({ reply: '⚠️ 图片分析服务暂时不可用（视觉模型均失败，配额或网络问题），请稍后重试，或直接描述缺陷内容，我将依据法规知识库回答。', model: 'error' }), { headers: { 'Content-Type': 'application/json', ...CORS_HEADERS } });
          }
        } catch (e) {
          console.error('[APIYI vision error]', e.message);
          return new Response(JSON.stringify({ reply: '⚠️ 图片分析服务暂时不可用（视觉模型均失败，配额或网络问题），请稍后重试，或直接描述缺陷内容，我将依据法规知识库回答。', model: 'error' }), { headers: { 'Content-Type': 'application/json', ...CORS_HEADERS } });
        }
      } else if (!dsVisionOk && !apiYiKey) {
        return new Response(JSON.stringify({ reply: '⚠️ 图片分析服务暂时不可用（视觉模型未配置），请稍后重试，或直接描述缺陷内容。', model: 'error' }), { headers: { 'Content-Type': 'application/json', ...CORS_HEADERS } });
      }
    } else {
      // 2026-08-30 修复：CF Pages Functions 请求墙钟约30s，DeepSeek 傍晚高峰响应慢→Worker被杀→前端500。
      // 1) DeepSeek 加 25s 超时；2) 超时/失败自动回退 APIYI gpt-4o-mini；3) 再失败返回友好提示（200），不再暴露500。
      apiUsed = 'DeepSeek';
      try {
        response = await fetch(`${DEEPSEEK_BASE}/chat/completions`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${env.DEEPSEEK_API_KEY_ENV || ''}`
          },
          body: JSON.stringify({
            model: DEEPSEEK_MODEL_TEXT,
            messages,
            temperature: 0.3,
            max_tokens: 4096,
            stream: false
          }),
          signal: AbortSignal.timeout(18000)
        });
      } catch (e) {
        console.error('[DeepSeek text error/timeout]', e.name, e.message);
        response = null;
      }
      if (!response || !response.ok) {
        const errInfo = response ? await response.text().catch(() => '') : 'timeout/network';
        console.error('[DeepSeek text failed]', response ? response.status : 'N/A', String(errInfo).substring(0, 200));
        if (apiYiKey) {
          apiUsed = 'API易 GPT-4o-mini';
          try {
            response = await fetch(`${APIYI_BASE}/chat/completions`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${apiYiKey}` },
              body: JSON.stringify({
                model: APIYI_MODEL_TEXT,
                messages,
                temperature: 0.3,
                max_tokens: 4096,
                stream: false
              }),
              signal: AbortSignal.timeout(8000)
            });
            if (!response.ok) {
              const errText = await response.text().catch(() => '');
              console.error('[APIYI text failed]', response.status, errText.substring(0, 200));
              return new Response(JSON.stringify({ reply: '⚠️ AI 服务暂时繁忙（DeepSeek 与备用模型均未响应），请稍后重试或直接描述内容。', model: 'error' }), { headers: { 'Content-Type': 'application/json', ...CORS_HEADERS } });
            }
          } catch (e2) {
            console.error('[APIYI text error]', e2.message);
            return new Response(JSON.stringify({ reply: '⚠️ AI 服务暂时繁忙（DeepSeek 与备用模型均未响应），请稍后重试或直接描述内容。', model: 'error' }), { headers: { 'Content-Type': 'application/json', ...CORS_HEADERS } });
          }
        } else {
          return new Response(JSON.stringify({ reply: '⚠️ AI 服务暂时繁忙（DeepSeek 未响应且未配置备用模型），请稍后重试或直接描述内容。', model: 'error' }), { headers: { 'Content-Type': 'application/json', ...CORS_HEADERS } });
        }
      }
    }

    const data = await response.json().catch(() => ({}));
    const reply = (data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content)
      ? data.choices[0].message.content : null;
    if (!reply) {
      console.error('[API] 空回复/异常结构', apiUsed);
      return new Response(JSON.stringify({ reply: '⚠️ AI 返回异常（' + apiUsed + '），请稍后重试或换种问法。', model: 'error' }), { headers: { 'Content-Type': 'application/json', ...CORS_HEADERS } });
    }
    const usage = data.usage || {};

    // ====== 2026-08-29：法规提问硬附加相关条款原文（借鉴DNV AI引用模式 + 发挥我们全文知识库优势） ======
    // PSC报告解析：附加缺陷条款；普通法规提问：附加命中条款原文（对症优先）
    let finalReply = reply;
    if (module === 'regulations') {
      try {
        if (isFileUploadParse) {
          const defectLaw = await matchDefectRegulations(request, message);
          if (defectLaw) finalReply = reply + '\n\n---\n\n' + defectLaw;
        } else {
          // 普通法规提问：全文词频检索（专有词加权，对症条款优先），硬附加原文（防模型凭记忆编造条款号）
                    // 2026-08-30：速查命中（PSC 高频速查）也附加对症条款原文——不再跳过；
          // 中文问题经 CN_TO_EN 映射检索，正文为对症段落（excerptAround）
          const sections = [];
          try {
            const hits = await searchFullTextShards(request, message, 3);
            for (const h of hits) {
              const body = (h.text || '').slice(0, 1300);
              sections.push(`【${h.title}】\n${body}`);
            }
          } catch (e) { console.error('[Law] fulltext failed:', e.message); }
          if (sections.length === 0) {
            try {
              const solas = await searchRegulationsKnowledge(request, message);
              if (solas) {
                const parts = solas.split('\n\n---\n\n').filter(s => s.trim() && !s.startsWith('【SOLAS 2024'));
                for (const p of parts.slice(0, 3)) sections.push(p.slice(0, 1500));
              }
            } catch (e) { /* 忽略 */ }
          }
          if (sections.length > 0) {
            finalReply = reply + '\n\n---\n\n【📖 相关法规原文（对症条款·来源可溯，请与官方原文核对）】\n\n' + sections.join('\n\n---\n\n');
          }
        }
      } catch (e) { console.error('[Law] append failed:', e.message); }
    }

    // ====== Log ======
    ctx.waitUntil(logToKV(env, {
        timestamp: new Date().toISOString(),
        message: message.slice(0, 200),
        module,
        hasImage,
        api: apiUsed,
        hasContext: ragUsed,
        isThinking: isThinkingMode,
        replyPreview: reply.slice(0, 300),
        model: data.model,
      usage: { prompt: usage.prompt_tokens, completion: usage.completion_tokens }
    }));

    // ====== Log query to memory system ======
    if (env && env.DB && memoryEntries.length > 0) {
      ctx.waitUntil(logQuery(env.DB, {
        module,
        question: message.slice(0, 200),
        topics: memoryEntries.map(m => m.topic),
        count: memoryEntries.length
      }));
    }

    return new Response(JSON.stringify({
      reply: finalReply,
      model: data.model,
      usage,
      rag: ragUsed,
      thinking: isThinkingMode,
      memoryUsed: memoryEntries.length
    }), {
      headers: { 'Content-Type': 'application/json', ...CORS_HEADERS }
    });

  } catch (err) {
    // 2026-08-30：500 必须留痕，便于定位（CF 日志面板可见）
    console.error('[chat.js 内部错误→500]', err && err.message ? err.message : String(err));
    return new Response(JSON.stringify({ error: '内部错误', ...(env.ENVIRONMENT === 'dev' ? { detail: err.message } : {}) }), {
      status: 500, headers: { 'Content-Type': 'application/json', ...CORS_HEADERS }
    });
  }
}
