-- Synthetic sample domain (a mid-size distributor). Illustrative only; not production data.
-- "Today" in this sample is 2026-12-22.
INSERT INTO owner VALUES ('o-fin','Finance data owner','owner'),('o-sales','Sales ops owner','owner'),
 ('o-dg','Data governance lead','steward'),('o-hr','HR policy owner','owner'),('o-chk','Independent checker','checker');
INSERT INTO concept VALUES ('active_customer','Customer with a paid invoice in the last 12 months','count','o-dg'),
 ('net_revenue','Invoiced revenue minus returns and discounts','INR','o-fin'),
 ('leave_policy','Rules for paid leave','text','o-hr');
INSERT INTO concept_scope VALUES ('active_customer','finance','Paid invoice in last 12 months','a-cust-fin'),
 ('active_customer','sales','Any order or quote in last 6 months','a-cust-sales'),
 ('net_revenue','group','Invoiced minus returns and discounts','a-rev'),
 ('leave_policy','group','Current leave rules','a-leave');
INSERT INTO contest VALUES ('active_customer','o-sales','o-dg','2026-10-01',NULL);
INSERT INTO asset VALUES ('a-cust-fin','table','active_customer','o-fin','Internal'),('a-cust-sales','table','active_customer','o-sales','Internal'),
 ('a-rev','table','net_revenue','o-fin','Confidential'),('a-leave','document','leave_policy','o-hr','Internal'),
 ('a-prompt-rev','prompt','net_revenue','o-fin','Internal'),('a-eval-cust','eval_set','active_customer','o-dg','Internal');
INSERT INTO version VALUES ('a-leave','v6','2025-04-01','v7','2026-09-01'),('a-leave','v7','2026-09-01',NULL,NULL),
 ('a-rev','r3','2026-04-01',NULL,NULL),('a-cust-fin','f1','2026-01-10',NULL,NULL),('a-cust-sales','s2','2026-03-10',NULL,NULL),
 ('a-prompt-rev','p1','2026-05-01',NULL,NULL),('a-eval-cust','e1','2026-05-01',NULL,NULL);
INSERT INTO certification VALUES ('a-leave','v6','Superseded','o-hr','o-chk',1,'2025-04-01','2026-03-31'),
 ('a-leave','v7','Certified','o-hr','o-chk',1,'2026-09-01','2027-08-31'),
 ('a-rev','r3','Expiring','o-fin','o-chk',0,'2026-01-15','2027-01-14'),
 ('a-cust-fin','f1','Certified','o-fin','o-chk',1,'2026-01-10','2027-01-31'),
 ('a-cust-sales','s2','Uncertified',NULL,NULL,NULL,NULL,NULL),
 ('a-prompt-rev','p1','Certified','o-fin','o-chk',1,'2026-05-01','2027-04-30'),
 ('a-eval-cust','e1','Uncertified',NULL,NULL,NULL,NULL,NULL);
INSERT INTO purpose VALUES ('answer_question',0,0),('kpi_report',0,0),('credit_decision',0,1),('quote_price',1,0);
INSERT INTO policy VALUES ('a-leave','answer_question','Internal'),('a-rev','kpi_report','Confidential'),
 ('a-cust-fin','kpi_report','Internal'),('a-cust-fin','answer_question','Internal');
INSERT INTO agent_card VALUES ('ag-hr','o-hr','Certified','confirm','Internal','2027-06-30'),('ag-fin','o-fin','Certified','suggest','Confidential','2027-01-31');
INSERT INTO agent_purpose VALUES ('ag-hr','answer_question'),('ag-fin','kpi_report'),('ag-fin','answer_question');
INSERT INTO governed_action VALUES ('create_ticket','document','asset state in (Certified, Expiring)','ticket opened',1,'confirm'),
 ('post_journal','table','period open and amount <= limit','ledger entry',0,'act');
INSERT INTO agent_action VALUES ('ag-hr','create_ticket'),('ag-fin','post_journal');
INSERT INTO app_user VALUES ('u1','Internal'),('u2','Confidential');
INSERT INTO decision VALUES
 ('d1','2026-11-03','ag-hr','u1','a-leave','v6','answer_question','ALLOW','NONE','shadow','ans-17',NULL,NULL),
 ('d2','2026-11-05','ag-hr','u1','a-leave','v6','answer_question','DENY','NOT_READABLE_STATE','enforce','ans-19','o-hr','2026-11-05'),
 ('d3','2026-11-20','ag-fin','u2','a-rev','r3','kpi_report','ALLOW','NONE','enforce','ans-40',NULL,NULL),
 ('d4','2026-12-02','ag-fin','u2','a-cust-sales','s2','kpi_report','DENY','NOT_READABLE_STATE','enforce','ans-51','o-sales','2026-12-09'),
 ('d5','2026-12-10','ag-hr','u1','a-rev','r3','answer_question','DENY','PURPOSE_NOT_ALLOWED','enforce','ans-60',NULL,NULL),
 ('d6','2026-12-12','ag-fin','u2','a-cust-fin','f1','kpi_report','ALLOW','NONE','enforce','ans-61',NULL,NULL);
INSERT INTO semantic_asset_link VALUES ('a-prompt-rev','net_revenue'),('a-eval-cust','active_customer');
