import {workspace} from '../workspace.js';

const page = {
  "title": "替班练折借旗",
  "module": "替班练折领用",
  "caption": "替班练折领用",
  "detail": "按签认样条分簇，每簇领一面在库旗；礼藏原件与借出旗跳过，一面旗只配一种折态。凑不齐时整单不占旗并报缺簇。",
  "path": "/practice_loans",
  "columns": [
    {"name": "code", "label": "领用单号"},
    {"name": "status", "label": "状态"},
    {"name": "cluster_count", "label": "申请簇数"},
    {"name": "matched_count", "label": "已配簇数"},
    {"name": "total_distance", "label": "总距离"},
    {"name": "missing_clusters", "label": "缺旗折态簇"},
    {"name": "items", "label": "分簇配旗明细"}
  ],
  "layout": "split",
  "view": "grid",
  "actions": [
    {
      "name": "allocate_practice_loan",
      "label": "按折态簇领用练折旗",
      "path": "/practice_loans/allocate",
      "fields": [
        {"name": "code", "label": "领用单号", "kind": "text", "initial": "LOAN-24"},
        {"name": "clusters", "label": "折态簇代表样（JSON 数组）", "kind": "json",
         "initial": ["EX-1", "EX-2"]}
      ],
      "help": "每簇领一面旗，自动挑总距离最短且不撞旗的一组；同号重试不新增领用单。",
      "roles": ["operator", "reviewer"],
      "success": "已写入"
    },
    {
      "name": "return_practice_flag",
      "label": "归还练折旗面",
      "path": "/practice_loans/return-flag",
      "fields": [
        {"name": "loan", "label": "领用单号", "kind": "text", "initial": "LOAN-24"},
        {"name": "flag", "label": "旗面号", "kind": "text", "initial": "FLAG-B2"}
      ],
      "help": "旗面归还后才重新进入可分旗池。",
      "roles": ["reviewer"],
      "success": "已归还"
    }
  ]
};

export const {title} = page;
export const key = "practice_loans";
export async function render(root, role) {
  await workspace(root, role, page);
}
