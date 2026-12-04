      // These members extend the client's SettingsWindowUI, preserving its art
      // and all stock tab handlers. The build tool injects them into that class.
      private var tankmatePane:Sprite;
      private var tankmateContent:Sprite;
      private var frontlineContent:Sprite;
      private var frontlineState:Object;
      private var frontlineDistance:DropdownMenu;
      private var frontlineStyle:DropdownMenu;
      private var frontlineDistanceLabel:TextField;
      private var frontlineStyleLabel:TextField;
      private var frontlineError:TextField;
      private var frontlineWelcome:SoundButtonEx;
      private var wwiiFactsContent:Sprite;
      private var wwiiFactsState:Object;
      private var wwiiFactsEnabled:CheckBox;
      private var wwiiFactsSize:DropdownMenu;
      private var wwiiFactsSizeLabel:TextField;
      private var wwiiFactsError:TextField;
      private var innerKeys:Array = [];
      private var tankmateInnerTabs:ButtonBarEx;
      private var tankmateKey:KeyInput;
      private var tankmateDeveloper:CheckBox;
      private var tankmateWelcome:SoundButtonEx;
      private var tankmateFieldSet:FieldSet;
      private var tankmateLabel:TextField;
      private var tankmateDescription:TextField;
      private var tankmateInputManager:Object;
      private var tankmateState:Object;
      private var tankmateSync:Boolean = false;
      private var tankmateCapture:Boolean = false;
      private var tankmateActive:Boolean = false;
      private var tankmateHooksReady:Boolean = false;
      private var tankmateDirty:Boolean = false;
      private static const TANKMATE_LINK:String = "tankmate.signal";
      private static const FRONTLINE_LINK:String = "frontline.settings";
      private static const WWII_FACTS_LINK:String = "battle.wwii-facts";
      // ViewStack is a small timeline placeholder, not the content rectangle.
      // These are the stock Settings tab dimensions in the bundled movie.
      private static const TANKMATE_CONTENT_WIDTH:Number = 802;
      private static const TANKMATE_CONTENT_HEIGHT:Number = 523;

      override protected function configUI() : void
      {
         super.configUI();
         tabs.addEventListener(IndexEvent.INDEX_CHANGE, this.onTankmateTab, false, 1000, true);
         var inputClass:Class = getDefinitionByName("scaleform.clik.managers.InputDelegate") as Class;
         this.tankmateInputManager = inputClass["getInstance"]();
         this.tankmateInputManager.addEventListener("input", this.onTankmateInput, false, 1000, true);
         addEventListener(Event.ENTER_FRAME, this.onTankmateFrame, false, 0, true);
         this.tankmateHooksReady = true;
      }

      override public function as_setData(data:Object) : void
      {
         var active:Boolean = this.tankmateActive;
         this.tankmateSync = true;
         super.as_setData(data);
         this.installTankmateTab();
         if(active)
         {
            tabs.selectedIndex = this.tankmateTabIndex();
         }
         this.tankmateSync = false;
         this.showTankmate(active);
      }

      public function as_setTankmateSettings(data:Object) : void
      {
         var newPanel:Boolean = this.tankmateState == null;
         this.tankmateState = data;
         this.installTankmateTab();
         this.tankmateDirty = Boolean(data.dirty);
         this.tankmateCapture = Boolean(data.capturing);
         this.syncTankmateControls();
         if(newPanel && this.tankmatePane != null)
         {
            this.refreshInnerTabs();
         }
      }

      public function as_setFrontlineSettings(data:Object) : void
      {
         var newPanel:Boolean = this.frontlineState == null;
         this.frontlineState = data;
         this.installTankmateTab();
         if(this.frontlineContent != null)
         {
            this.syncFrontlineControls();
            if(newPanel)
            {
               this.refreshInnerTabs();
            }
         }
      }

      public function as_setWwiiFactsSettings(data:Object) : void
      {
         var newPanel:Boolean = this.wwiiFactsState == null;
         this.wwiiFactsState = data;
         this.installTankmateTab();
         if(this.wwiiFactsContent != null)
         {
            this.syncWwiiFactsControls();
            if(newPanel)
            {
               this.refreshInnerTabs();
            }
         }
      }

      private function makeTankmateComponent(name:String) : Object
      {
         var componentClass:Class = getDefinitionByName(name) as Class;
         return new componentClass();
      }

      private function makeTankmateText() : TextField
      {
         var text:TextField = new TextField();
         var format:TextFormat = new TextFormat("$TextFont", 12, 0x969687);
         format.align = "left";
         format.leading = 2;
         text.defaultTextFormat = format;
         text.embedFonts = true;
         text.selectable = false;
         text.mouseEnabled = false;
         return text;
      }

      private function buildTankmatePane() : void
      {
         this.tankmatePane = new Sprite();
         this.tankmatePane.x = view.x;
         this.tankmatePane.y = view.y;
         this.tankmatePane.visible = false;
         // Native controls need a stage before validateNow initializes them.
         addChild(this.tankmatePane);
         var background:Object = this.makeTankmateComponent("Window_BGForm");
         background.width = TANKMATE_CONTENT_WIDTH;
         background.height = TANKMATE_CONTENT_HEIGHT;
         this.tankmatePane.addChild(background);
         this.tankmateFieldSet = this.makeTankmateComponent("FieldSet") as FieldSet;
         this.tankmateFieldSet.x = 2;
         this.tankmateFieldSet.y = 34;
         this.tankmateFieldSet.width = TANKMATE_CONTENT_WIDTH - 4;
         this.tankmateFieldSet.height = TANKMATE_CONTENT_HEIGHT - 36;
         this.tankmateFieldSet.showLabel = false;
         this.tankmatePane.addChild(this.tankmateFieldSet);

         this.tankmateInnerTabs = this.makeTankmateComponent("ButtonBarEx") as ButtonBarEx;
         this.tankmateInnerTabs.itemRendererName = "SmallTabButton";
         this.tankmateInnerTabs.autoSize = "right";
         this.tankmateInnerTabs.paddingHorizontal = 15;
         this.tankmateInnerTabs.x = 2;
         this.tankmateInnerTabs.y = 0;
         this.tankmateInnerTabs.width = TANKMATE_CONTENT_WIDTH - 4;
         this.tankmateInnerTabs.height = 28;
         this.tankmatePane.addChild(this.tankmateInnerTabs);
         this.tankmateInnerTabs.addEventListener(IndexEvent.INDEX_CHANGE, this.onInnerTab, false, 0, true);
         this.tankmateContent = new Sprite();
         this.tankmatePane.addChild(this.tankmateContent);

         this.tankmateLabel = this.makeTankmateText();
         this.tankmateLabel.x = 24;
         this.tankmateLabel.y = 65;
         this.tankmateLabel.width = 350;
         this.tankmateLabel.height = 28;
         this.tankmateContent.addChild(this.tankmateLabel);

         this.tankmateKey = this.makeTankmateComponent("KeyInputUI") as KeyInput;
         this.tankmateKey.x = 414;
         this.tankmateKey.y = 62;
         this.tankmateContent.addChild(this.tankmateKey);
         this.tankmateKey.addEventListener(Event.SELECT, this.onTankmateCapture, false, 0, true);
         this.tankmateKey.validateNow();
         this.tankmateKey.keys = [];

         this.tankmateDeveloper = this.makeTankmateComponent("CheckBox") as CheckBox;
         this.tankmateDeveloper.x = 24;
         this.tankmateDeveloper.y = 112;
         this.tankmateDeveloper.width = 550;
         this.tankmateContent.addChild(this.tankmateDeveloper);
         this.tankmateDeveloper.addEventListener(Event.SELECT, this.onTankmateDeveloper, false, 0, true);

         this.tankmateDescription = this.makeTankmateText();
         this.tankmateDescription.x = 44;
         this.tankmateDescription.y = 140;
         this.tankmateDescription.width = 650;
         this.tankmateDescription.height = 60;
         this.tankmateDescription.multiline = true;
         this.tankmateDescription.wordWrap = true;
         this.tankmateContent.addChild(this.tankmateDescription);
         var underline:Object = this.makeTankmateComponent("KeyItemUnderlineUI");
         underline.x = 24;
         underline.y = 96;
         underline.width = TANKMATE_CONTENT_WIDTH - 48;
         this.tankmateContent.addChild(underline);
         this.tankmateWelcome = this.makeWelcomeButton(this.tankmateContent, TANKMATE_LINK);
         this.buildFrontlinePane();
         this.buildWwiiFactsPane();
         this.refreshInnerTabs();
         this.syncTankmateControls();
      }

      private function buildFrontlinePane() : void
      {
         this.frontlineContent = new Sprite();
         this.tankmatePane.addChild(this.frontlineContent);
         this.frontlineDistanceLabel = this.frontlineLabel(65);
         this.frontlineStyleLabel = this.frontlineLabel(113);
         this.frontlineDistance = this.frontlineMenu(62, 3);
         this.frontlineStyle = this.frontlineMenu(110, 2);
         this.frontlineError = this.frontlineLabel(160);
         this.frontlineError.visible = false;
         this.frontlineWelcome = this.makeWelcomeButton(this.frontlineContent, FRONTLINE_LINK);
         this.syncFrontlineControls();
      }

      private function makeWelcomeButton(parent:Sprite, link:String) : SoundButtonEx
      {
         var button:SoundButtonEx = this.makeTankmateComponent(Linkages.BUTTON_BLACK) as SoundButtonEx;
         button.x = 24;
         button.y = 218;
         button.setSize(230, 28);
         button.data = link;
         button.visible = false;
         parent.addChild(button);
         button.addEventListener(ButtonEvent.CLICK, this.onWelcomeClick, false, 0, true);
         return button;
      }

      private function buildWwiiFactsPane() : void
      {
         this.wwiiFactsContent = new Sprite();
         this.tankmatePane.addChild(this.wwiiFactsContent);
         this.wwiiFactsEnabled = this.makeTankmateComponent("CheckBox") as CheckBox;
         this.wwiiFactsEnabled.x = 24;
         this.wwiiFactsEnabled.y = 62;
         this.wwiiFactsEnabled.width = 550;
         this.wwiiFactsContent.addChild(this.wwiiFactsEnabled);
         this.wwiiFactsEnabled.addEventListener(Event.SELECT, this.onWwiiFactsEnabled, false, 0, true);
         this.wwiiFactsSizeLabel = this.makeTankmateText();
         this.wwiiFactsSizeLabel.x = 24;
         this.wwiiFactsSizeLabel.y = 113;
         this.wwiiFactsSizeLabel.width = 350;
         this.wwiiFactsSizeLabel.height = 28;
         this.wwiiFactsContent.addChild(this.wwiiFactsSizeLabel);
         this.wwiiFactsSize = this.makeTankmateComponent("DropdownMenuUI") as DropdownMenu;
         this.wwiiFactsSize.dropdown = "DropdownMenu_ScrollingList";
         this.wwiiFactsSize.itemRenderer = "DropDownListItemRendererSound";
         this.wwiiFactsSize.x = 414;
         this.wwiiFactsSize.y = 110;
         this.wwiiFactsSize.width = 156;
         this.wwiiFactsSize.rowCount = 3;
         this.wwiiFactsSize.dataProvider = new DataProvider([]);
         this.wwiiFactsContent.addChild(this.wwiiFactsSize);
         this.wwiiFactsSize.addEventListener(ListEvent.INDEX_CHANGE, this.onWwiiFactsSize, false, 0, true);
         this.wwiiFactsError = this.makeTankmateText();
         this.wwiiFactsError.x = 24;
         this.wwiiFactsError.y = 160;
         this.wwiiFactsError.width = 550;
         this.wwiiFactsError.height = 28;
         this.wwiiFactsError.visible = false;
         this.wwiiFactsContent.addChild(this.wwiiFactsError);
         this.syncWwiiFactsControls();
      }

      private function syncWwiiFactsControls() : void
      {
         var data:Object = this.wwiiFactsState;
         if(data != null)
         {
            this.tankmateSync = true;
            this.wwiiFactsEnabled.label = data.enabledLabel;
            this.wwiiFactsEnabled.selected = Boolean(data.enabled);
            this.wwiiFactsSizeLabel.text = data.sizeLabel;
            if(this.wwiiFactsSize.dataProvider.length == 0)
            {
               this.wwiiFactsSize.dataProvider = this.frontlineChoices(data.sizeLabels);
            }
            this.wwiiFactsSize.selectedIndex = int(data.size);
            this.wwiiFactsError.text = data.saveErrorLabel;
            this.wwiiFactsError.visible = Boolean(data.error);
            this.tankmateSync = false;
         }
      }

      private function onWwiiFactsEnabled(event:Event) : void
      {
         if(!this.tankmateSync && this.wwiiFactsState != null)
         {
            onSettingsChangeS(WWII_FACTS_LINK, {action:"enabled", value:Boolean(this.wwiiFactsEnabled.selected)});
         }
      }

      private function onWwiiFactsSize(event:ListEvent) : void
      {
         if(!this.tankmateSync && this.wwiiFactsState != null && event.index >= 0)
         {
            onSettingsChangeS(WWII_FACTS_LINK, {action:"size", index:event.index});
         }
      }

      private function setWelcomeLabel(button:SoundButtonEx, label:String) : void
      {
         button.visible = label != null && label.length > 0;
         if(button.visible)
         {
            button.label = label;
         }
      }

      private function onWelcomeClick(event:ButtonEvent) : void
      {
         var button:SoundButtonEx = event.currentTarget as SoundButtonEx;
         onSettingsChangeS(String(button.data), {action:"show_welcome"});
      }

      private function syncFrontlineControls() : void
      {
         var data:Object = this.frontlineState;
         if(data == null)
         {
            return;
         }
         this.tankmateSync = true;
         this.frontlineDistanceLabel.text = data.checkDistanceLabel;
         this.frontlineStyleLabel.text = data.lineStyleLabel;
         this.frontlineError.text = data.saveErrorLabel;
         this.frontlineError.visible = Boolean(data.error);
         this.setWelcomeLabel(this.frontlineWelcome, data.welcomeLabel);
         if(this.frontlineDistance.dataProvider.length == 0)
         {
            this.frontlineDistance.dataProvider = this.frontlineChoices(data.distanceLabels);
            this.frontlineStyle.dataProvider = this.frontlineChoices(data.styleLabels);
         }
         this.frontlineDistance.selectedIndex = int(data.distance);
         this.frontlineStyle.selectedIndex = int(data.style);
         this.tankmateSync = false;
      }

      private function frontlineChoices(labels:Array) : DataProvider
      {
         var rows:Array = [];
         for each(var label:String in labels)
         {
            rows.push({label:label});
         }
         return new DataProvider(rows);
      }

      private function frontlineLabel(top:Number) : TextField
      {
         var label:TextField = this.makeTankmateText();
         label.x = 24;
         label.y = top;
         label.width = 350;
         label.height = 28;
         this.frontlineContent.addChild(label);
         return label;
      }

      private function frontlineMenu(top:Number, rowCount:int) : DropdownMenu
      {
         var dropdown:DropdownMenu = this.makeTankmateComponent("DropdownMenuUI") as DropdownMenu;
         dropdown.dropdown = "DropdownMenu_ScrollingList";
         dropdown.itemRenderer = "DropDownListItemRendererSound";
         dropdown.x = 414;
         dropdown.y = top;
         dropdown.width = 156;
         dropdown.rowCount = rowCount;
         dropdown.dataProvider = new DataProvider([]);
         this.frontlineContent.addChild(dropdown);
         dropdown.addEventListener(ListEvent.INDEX_CHANGE, this.onFrontlineChoice, false, 0, true);
         return dropdown;
      }

      private function onFrontlineChoice(event:ListEvent) : void
      {
         if(!this.tankmateSync && this.frontlineState != null && event.index >= 0)
         {
            onSettingsChangeS(FRONTLINE_LINK, {
               action:event.currentTarget == this.frontlineDistance ? "distance" : "style", index:event.index});
         }
      }

      private function refreshInnerTabs() : void
      {
         var selected:String = this.innerKeys[this.tankmateInnerTabs.selectedIndex];
         var rows:Array = [];
         this.innerKeys = [];
         if(this.tankmateState != null)
         {
            this.innerKeys.push("tankmate");
            rows.push({label:"Tankmate Signal"});
         }
         if(this.frontlineState != null)
         {
            this.innerKeys.push("frontline");
            rows.push({label:"Frontline"});
         }
         if(this.wwiiFactsState != null)
         {
            this.innerKeys.push("wwiiFacts");
            rows.push({label:"WWII Facts"});
         }
         this.tankmateInnerTabs.dataProvider = new DataProvider(rows);
         this.tankmateInnerTabs.selectedIndex = Math.max(0, this.innerKeys.indexOf(selected));
         this.onInnerTab(null);
      }

      private function onInnerTab(event:Event) : void
      {
         var selected:String = this.innerKeys[this.tankmateInnerTabs.selectedIndex];
         this.tankmateContent.visible = selected == "tankmate";
         this.frontlineContent.visible = selected == "frontline";
         this.wwiiFactsContent.visible = selected == "wwiiFacts";
         if(!this.tankmateContent.visible && this.tankmateCapture)
         {
            this.tankmateCapture = false;
            onSettingsChangeS(TANKMATE_LINK, {action:"cancel_capture"});
         }
      }

      private function tankmateTabIndex() : int
      {
         if(tabs.dataProvider == null)
         {
            return -1;
         }
         for(var i:int = 0; i < tabs.dataProvider.length; i++)
         {
            if(tabs.dataProvider[i].alias == "tankmateMods")
            {
               return i;
            }
         }
         return -1;
      }

      private function installTankmateTab() : void
      {
         if(tabs.dataProvider == null || (this.tankmateState == null && this.frontlineState == null && this.wwiiFactsState == null))
         {
            return;
         }
         var labelState:Object = this.tankmateState != null ? this.tankmateState :
            (this.frontlineState != null ? this.frontlineState : this.wwiiFactsState);
         var label:String = labelState.modsLabel;
         var index:int = this.tankmateTabIndex();
         if(index == -1)
         {
            tabs.dataProvider.push(new TabsDataVo({label:label, linkage:"tankmateMods", alias:"tankmateMods"}));
            tabs.dataProvider.invalidate();
         }
         else if(tabs.dataProvider[index].label != label)
         {
            tabs.dataProvider[index].label = label;
            tabs.dataProvider.invalidate();
         }
      }

      private function onTankmateTab(event:Event) : void
      {
         var index:int = this.tankmateTabIndex();
         if(this.tankmateSync || (index >= 0 && tabs.selectedIndex == index))
         {
            event.stopImmediatePropagation();
            if(!this.tankmateSync)
            {
               this.showTankmate(true);
            }
            return;
         }
         this.showTankmate(false);
      }

      private function showTankmate(active:Boolean) : void
      {
         this.tankmateActive = active;
         if(active && this.tankmatePane == null && this.tankmateHooksReady)
         {
            this.buildTankmatePane();
         }
         if(this.tankmatePane != null)
         {
            this.tankmatePane.visible = active;
         }
         view.visible = !active;
         if(!active && this.tankmateCapture)
         {
            this.tankmateCapture = false;
            onSettingsChangeS(TANKMATE_LINK, {action:"cancel_capture"});
         }
      }

      private function syncTankmateControls() : void
      {
         if(this.tankmatePane == null || this.tankmateState == null)
         {
            return;
         }
         this.tankmateSync = true;
         this.tankmateLabel.text = this.tankmateState.hotkeyLabel;
         this.tankmateDeveloper.label = this.tankmateState.devLabel;
         this.tankmateDeveloper.selected = Boolean(this.tankmateState.dev_mode);
         this.tankmateDescription.text = this.tankmateState.devDescription;
         this.setWelcomeLabel(this.tankmateWelcome, this.tankmateState.welcomeLabel);
         this.tankmateKey.selected = this.tankmateCapture;
         this.tankmateKey.label = this.tankmateState.shortcutLabel;
         this.tankmateKey.validateNow();
         this.tankmateKey.textField.text = this.tankmateState.shortcutLabel;
         this.tankmateKey.alert.visible = false;
         this.tankmateSync = false;
      }

      private function onTankmateCapture(event:Event) : void
      {
         if(!this.tankmateSync)
         {
            this.tankmateCapture = Boolean(this.tankmateKey.selected);
            onSettingsChangeS(TANKMATE_LINK, {action:this.tankmateCapture ? "capture" : "cancel_capture"});
         }
      }

      private function onTankmateDeveloper(event:Event) : void
      {
         if(!this.tankmateSync)
         {
            onSettingsChangeS(TANKMATE_LINK, {action:"dev_mode", value:Boolean(this.tankmateDeveloper.selected)});
         }
      }

      private function onTankmateInput(event:Event) : void
      {
         if(this.tankmateActive && this.tankmateContent != null && this.tankmateContent.visible && this.tankmateCapture)
         {
            event.preventDefault();
            event.stopImmediatePropagation();
            var details:Object = Object(event).details;
            if(details.value == "keyDown")
            {
               onSettingsChangeS(TANKMATE_LINK, {action:"key", code:Number(details.code)});
            }
         }
      }

      private function onTankmateFrame(event:Event) : void
      {
         this.installTankmateTab();
         if(this.tankmateActive)
         {
            view.visible = false;
         }
         if(this.tankmateDirty || (this.frontlineState != null && Boolean(this.frontlineState.dirty))
            || (this.wwiiFactsState != null && Boolean(this.wwiiFactsState.dirty)))
         {
            applyBtn.enabled = true;
         }
         if(this.tankmatePane != null && this.tankmateState != null)
         {
            this.tankmateKey.textField.text = this.tankmateState.shortcutLabel;
            this.tankmateKey.alert.visible = false;
         }
      }

      override protected function onDispose() : void
      {
         removeEventListener(Event.ENTER_FRAME, this.onTankmateFrame);
         tabs.removeEventListener(IndexEvent.INDEX_CHANGE, this.onTankmateTab);
         if(this.tankmateInputManager != null)
         {
            this.tankmateInputManager.removeEventListener("input", this.onTankmateInput);
            this.tankmateInputManager = null;
         }
         if(this.tankmatePane != null)
         {
            this.tankmateKey.removeEventListener(Event.SELECT, this.onTankmateCapture);
            this.tankmateDeveloper.removeEventListener(Event.SELECT, this.onTankmateDeveloper);
            this.tankmateKey.dispose();
            this.tankmateDeveloper.dispose();
            this.wwiiFactsEnabled.removeEventListener(Event.SELECT, this.onWwiiFactsEnabled);
            this.wwiiFactsEnabled.dispose();
            this.wwiiFactsSize.removeEventListener(ListEvent.INDEX_CHANGE, this.onWwiiFactsSize);
            this.wwiiFactsSize.dispose();
            this.tankmateWelcome.removeEventListener(ButtonEvent.CLICK, this.onWelcomeClick);
            this.frontlineWelcome.removeEventListener(ButtonEvent.CLICK, this.onWelcomeClick);
            this.tankmateWelcome.dispose();
            this.frontlineWelcome.dispose();
            this.frontlineDistance.removeEventListener(ListEvent.INDEX_CHANGE, this.onFrontlineChoice);
            this.frontlineStyle.removeEventListener(ListEvent.INDEX_CHANGE, this.onFrontlineChoice);
            this.frontlineDistance.dispose();
            this.frontlineStyle.dispose();
            this.tankmateInnerTabs.removeEventListener(IndexEvent.INDEX_CHANGE, this.onInnerTab);
            this.tankmateInnerTabs.dispose();
            this.tankmateFieldSet.dispose();
            removeChild(this.tankmatePane);
            this.tankmatePane = null;
         }
         super.onDispose();
      }
