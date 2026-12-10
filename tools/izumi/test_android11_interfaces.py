#!/usr/bin/env python3
"""Exercise selected real kernel functions with host fault injection, not hardware."""
from pathlib import Path
import subprocess,tempfile
root=Path(__file__).resolve().parents[2]
def function(src,name):
 start=src.index(name);start=src.rfind('\n',0,start)+1
 a=src.index('{',start);depth=1;b=a+1
 while depth:
  depth+=(src[b]=='{')-(src[b]=='}');b+=1
 return src[start:b]+'\n'
cap=(root/'security/commoncap.c').read_text()
branch=cap[cap.index('\tcase PR_CAP_AMBIENT:'):cap.index('\n\tdefault:',cap.index('\tcase PR_CAP_AMBIENT:'))]
header=r'''
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <linux/prctl.h>
#define cap_valid(c) ((c)<=36)
#define cap_raised(s,c) (((s)>>(c))&1)
#define cap_raise(s,c) ((s)|=UINT64_C(1)<<(c))
#define cap_lower(s,c) ((s)&=~(UINT64_C(1)<<(c)))
#define cap_clear(s) ((s)=0)
#define cap_intersect(a,b) ((a)&(b))
#define cap_issubset(a,b) (((a)&~(b))==0)
#define SECURE_KEEP_CAPS 1
static int keepcaps;
#define issecure(s) keepcaps
struct cred {uint64_t cap_ambient,cap_permitted,cap_inheritable,cap_effective;unsigned uid,euid,suid;};
static struct cred current;
static int live,fail_alloc;
static struct cred *current_cred(void) {return &current;}
static struct cred *prepare_creds(void) {if(fail_alloc)return NULL;struct cred *p=malloc(sizeof(*p));assert(p);*p=current;live++;return p;}
static int commit_creds(struct cred *p) {current=*p;free(p);live--;return 0;}
'''
code=header+function((root/'include/linux/cred.h').read_text(),'static inline bool cap_ambient_invariant_ok')+function(cap,'static inline void cap_emulate_setxuid')
code+='int ambient(int option,unsigned long arg2,unsigned long arg3,unsigned long arg4,unsigned long arg5) {struct cred *new;switch(option){\n'+branch+'\ndefault:return -EINVAL;}}\n'
code+=r'''
#define call(op,cap) ambient(PR_CAP_AMBIENT,op,cap,0,0)
static void test_caps(void) {
 for(unsigned cap=0;cap<=36;cap++) {
  current=(struct cred){0};
  assert(call(PR_CAP_AMBIENT_RAISE,cap)==-EPERM);
  cap_raise(current.cap_permitted,cap);
  assert(call(PR_CAP_AMBIENT_RAISE,cap)==-EPERM);
  cap_raise(current.cap_inheritable,cap);
  assert(call(PR_CAP_AMBIENT_RAISE,cap)==0);
  assert(call(PR_CAP_AMBIENT_IS_SET,cap)==1);
  assert(cap_ambient_invariant_ok(&current));assert(live==0);
  fail_alloc=1;assert(call(PR_CAP_AMBIENT_LOWER,cap)==-ENOMEM);fail_alloc=0;
  assert(call(PR_CAP_AMBIENT_IS_SET,cap)==1);
  assert(call(PR_CAP_AMBIENT_LOWER,cap)==0);
  assert(call(PR_CAP_AMBIENT_IS_SET,cap)==0);
  assert(call(PR_CAP_AMBIENT_RAISE,cap)==0);
  assert(call(PR_CAP_AMBIENT_CLEAR_ALL,0)==0);assert(current.cap_ambient==0);
 }
 assert(call(PR_CAP_AMBIENT_RAISE,37)==-EINVAL);
 assert(call(PR_CAP_AMBIENT_RAISE,~0UL)==-EINVAL);
 assert(ambient(PR_CAP_AMBIENT,PR_CAP_AMBIENT_CLEAR_ALL,0,1,0)==-EINVAL);
 assert(ambient(PR_CAP_AMBIENT,PR_CAP_AMBIENT_IS_SET,0,0,1)==-EINVAL);
 assert(call(999,0)==-EINVAL);
 for(keepcaps=0;keepcaps<=1;keepcaps++) {
  struct cred old={.uid=0,.euid=0,.suid=0};
  struct cred new={.uid=1000,.euid=1000,.suid=1000,.cap_ambient=1,.cap_permitted=1,.cap_effective=1};
  cap_emulate_setxuid(&new,&old);
  assert(new.cap_ambient==0 && new.cap_effective==0);
  assert(new.cap_permitted==(unsigned)keepcaps);
 }
 assert(live==0);
 puts("PASS: ambient capability bounds, denied escalation, allocation failure, query/lower/clear and setuid privilege drop");
}
#define INVALID_UID UINT32_MAX
#define uid_valid(u) ((u)!=INVALID_UID)
#define uid_lte(a,b) ((a)<=(b))
#define FRA_UID_START 18
#define FRA_UID_END 19
#define FRA_UID_RANGE 20
struct fib_rule_uid_range {uint32_t start,end;};
struct nlattr {size_t len;uint32_t data[2];};
static unsigned nla_get_u32(struct nlattr *p){return p->data[0];}
static size_t nla_len(struct nlattr *p){return p->len;}
static void *nla_data(struct nlattr *p){return p->data;}
'''
fib=(root/'net/core/fib_rules.c').read_text()
code+=function(fib,'static inline uid_t fib_nl_uid')+function(fib,'static int fib_nl_uid_range')
code+=r'''
static void test_uid(void) {
 struct nlattr *tb[21]={0},r={8,{10000,19999}},s={4,{10000,0}},e={4,{19999,0}};uid_t lo,hi;
 assert(fib_nl_uid_range(tb,&lo,&hi)==0 && lo==INVALID_UID && hi==INVALID_UID);
 tb[20]=&r;assert(fib_nl_uid_range(tb,&lo,&hi)==0 && lo==10000 && hi==19999);
 for(unsigned n=0;n<=16;n++) {if(n==8)continue;r.len=n;assert(fib_nl_uid_range(tb,&lo,&hi)==-EINVAL);}r.len=8;
 r.data[0]=20000;assert(fib_nl_uid_range(tb,&lo,&hi)==-EINVAL);r.data[0]=10000;
 r.data[1]=INVALID_UID;assert(fib_nl_uid_range(tb,&lo,&hi)==-EINVAL);r.data[1]=19999;
 tb[18]=&s;assert(fib_nl_uid_range(tb,&lo,&hi)==-EINVAL);tb[20]=NULL;
 assert(fib_nl_uid_range(tb,&lo,&hi)==-EINVAL);tb[19]=&e;
 assert(fib_nl_uid_range(tb,&lo,&hi)==0 && lo==10000 && hi==19999);
 tb[18]=NULL;assert(fib_nl_uid_range(tb,&lo,&hi)==-EINVAL);
 puts("PASS: modern/legacy UID ranges, unset wildcard, truncated/oversized/conflicting/invalid input rejection");
}
int main(void){test_caps();test_uid();return 0;}
'''
with tempfile.TemporaryDirectory(prefix='izumi-interfaces-') as d:
 p=Path(d);(p/'test.c').write_text(code)
 subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-g',str(p/'test.c'),'-o',str(p/'test')],check=True)
 subprocess.run([str(p/'test')],check=True)
print('Host models only: ARM kernel execution, concurrency and radio functionality remain device tests.')
