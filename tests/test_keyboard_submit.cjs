const test = require('node:test');
const assert = require('node:assert/strict');
const keyboard = require('../frontend/keyboard-submit.js');

function eventFor({key='Enter',tag='input',type='text',form='login',shiftKey=false,isComposing=false,repeat=false,submitting=false}={}){
  let submitted=0,prevented=0;
  const dataset={submitting:String(submitting)};
  if(form!==null)dataset.form=form;
  const formElement={dataset,requestSubmit(){submitted++;}};
  const target={matches(selector){if(selector==='textarea')return tag==='textarea';return tag==='input'&&selector.startsWith('input:')&&!['button','submit','reset','checkbox','radio','file'].includes(type);},closest(){return formElement;}};
  const event={key,target,shiftKey,isComposing,repeat,preventDefault(){prevented++;}};
  return {event,formElement,submitted:()=>submitted,prevented:()=>prevented};
}

test('Enter submits a text field form once',()=>{
  const state=eventFor();
  assert.equal(keyboard.handle(state.event),true);
  assert.equal(state.prevented(),1);
  assert.equal(state.submitted(),1);
  const untagged=eventFor({form:null});
  assert.equal(keyboard.handle(untagged.event),true);
  assert.equal(untagged.submitted(),1);
});

test('Enter sends the concierge while Shift+Enter keeps a newline',()=>{
  const send=eventFor({tag:'textarea',form:'concierge'});
  assert.equal(keyboard.handle(send.event),true);
  assert.equal(send.submitted(),1);
  const newline=eventFor({tag:'textarea',form:'concierge',shiftKey:true});
  assert.equal(keyboard.handle(newline.event),false);
  assert.equal(newline.prevented(),0);
  assert.equal(newline.submitted(),0);
});

test('Enter does not submit other textareas, selects, IME composition or an in-flight form',()=>{
  for(const state of [eventFor({tag:'textarea',form:'trip-comment'}),eventFor({tag:'select'}),eventFor({isComposing:true}),eventFor({submitting:true})]){
    assert.equal(keyboard.handle(state.event),false);
    assert.equal(state.prevented(),0);
    assert.equal(state.submitted(),0);
  }
});
